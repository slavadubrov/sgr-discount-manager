"""SGR Discount Manager - AI-powered pricing negotiation.

This package provides an LLM-based pricing agent that uses Schema-Guided
Reasoning (SGR): the model returns a schema-constrained discount proposal, and
application code approves or rejects it using context from a hybrid feature
store.

Example:
    >>> from sgr import pricing_agent
    >>> response = pricing_agent("I want a discount!", "user_102")
"""

from .agent import approve_discount, pricing_agent
from .models.schemas import FeatureLookup, GeneralResponse, PricingLogic, RouterSchema

__all__ = [
    "FeatureLookup",
    "GeneralResponse",
    "PricingLogic",
    "RouterSchema",
    "approve_discount",
    "pricing_agent",
]
