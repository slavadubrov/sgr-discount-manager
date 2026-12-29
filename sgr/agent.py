"""A pricing agent: the model proposes a discount, code decides.

The agent routes the request, fetches data for the authenticated caller, asks the model for a
proposal in a fixed schema, and approves or rejects the number in `approve_discount`.
"""

import sys
from decimal import ROUND_DOWN, Decimal

from openai import OpenAIError

from .config.constants import (
    DEFAULT_API_BASE_URL,
    DEFAULT_CHURN_PROBABILITY,
    LOW_CHURN_MAX_DISCOUNT,
    LOW_CHURN_THRESHOLD,
    MAX_DISCOUNT,
)
from .models.schemas import PricingLogic, RouterSchema
from .prompts.pricing import ASSISTANT_FETCH_MESSAGE, build_pricing_context_prompt
from .prompts.routing import build_routing_prompt
from .store.hybrid_store import HybridFeatureStore
from .utils.llm_client import LLMClient, NoModelServer


def approve_discount(offer: PricingLogic, context: dict) -> Decimal:
    """Enforce the pricing policy independently of the model's explanation."""
    cart_value = Decimal(str(context["current_cart_value"]))
    margin = Decimal(str(context["cart_profit_margin"]))
    churn = Decimal(str(context.get("churn_probability", DEFAULT_CHURN_PROBABILITY)))
    proposed = Decimal(str(offer.max_discount_percent))

    if not all(value.is_finite() for value in (cart_value, margin, churn, proposed)):
        raise ValueError("Pricing values must be finite")
    if cart_value <= 0 or not all(Decimal("0") <= v <= Decimal("1") for v in (margin, churn)):
        raise ValueError("Invalid pricing context")

    # A customer who will probably stay gets a smaller discount.
    highest = LOW_CHURN_MAX_DISCOUNT if churn < LOW_CHURN_THRESHOLD else MAX_DISCOUNT
    if not Decimal("0") <= proposed <= highest:
        raise ValueError("Proposed discount violates pricing policy")
    # Policy rounds down to hundredths of a percentage point before approval.
    approved = proposed.quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    gross_profit = cart_value * margin
    discount_cost = cart_value * approved / Decimal("100")
    policy_cap = min(margin * Decimal("100"), highest)
    if not Decimal("0") <= approved <= policy_cap or discount_cost > gross_profit:
        raise ValueError("Proposed discount violates pricing policy")

    return approved


def pricing_agent(user_query: str, user_id: str) -> str:
    """Integrate routing, context, and pricing; user_id is caller-authenticated."""
    llm = LLMClient()
    history = [
        {"role": "system", "content": build_routing_prompt(user_id)},
        {"role": "user", "content": user_query},
    ]

    # 1. Routing
    print(f"🤖 Processing: '{user_query}' for {user_id}")
    decision = llm.run_sgr(history, RouterSchema)
    print(f"📍 Routing decision: {decision.action.tool_name}")
    if decision.action.tool_name == "respond":
        return decision.action.content

    # 2. Customer data, for the authenticated user_id and never for the ID that the model wrote
    print(f"🔍 Fetching features for {user_id}...")
    context = HybridFeatureStore().get_user_context(user_id)
    if not context:
        return "Error: User profile not found."
    print(
        f"   [Data] LTV: ${context.get('user_ltv')} | Margin: {context['cart_profit_margin']:.1%}"
    )
    if "churn_probability" not in context:
        print(f"   [Data] No history: churn probability {DEFAULT_CHURN_PROBABILITY} assumed")

    history.append({"role": "assistant", "content": ASSISTANT_FETCH_MESSAGE})
    history.append(
        {
            "role": "user",
            "content": build_pricing_context_prompt(
                churn_prob=context.get("churn_probability", DEFAULT_CHURN_PROBABILITY),
                cart_val=context["current_cart_value"],
                margin=context["cart_profit_margin"],
                user_ltv=context.get("user_ltv", 0),
            ),
        }
    )

    # 3. The model proposes, code decides
    print("🧠 Proposing Offer (Schema Enforced)...")
    offer = llm.run_sgr(history, PricingLogic)
    print(f"   [Audit] Math: {offer.margin_math}")
    print(f"   [Audit] Proposed Discount: {offer.max_discount_percent}%")
    try:
        approved_discount = approve_discount(offer, context)
    except ValueError as error:
        print(f"   [Audit] Rejected: {error}")
        return "No discount approved: the proposal failed the pricing policy."
    print(f"   [Audit] Approved Discount: {approved_discount}%")

    return f"Illustrative approved discount: {approved_discount}%. No coupon has been issued."


def main() -> None:
    try:
        reply = pricing_agent("I want a discount or I'm leaving!", "user_102")
    except (OpenAIError, NoModelServer) as error:
        sys.exit(
            f"No answer from a vLLM server at {DEFAULT_API_BASE_URL}: {error}\n"
            "README.md, 'Run the agent', shows how to start one."
        )
    except FileNotFoundError as error:
        sys.exit(str(error))
    print(f"\n💬 Final Reply: {reply}")


if __name__ == "__main__":
    main()
