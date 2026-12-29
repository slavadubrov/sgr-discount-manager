# SGR Discount Manager

A small pricing agent. A model on your vLLM server proposes a discount in a fixed JSON schema, and plain Python approves or rejects the number.

It is the code of the article [Schema-Guided Reasoning: vLLM, XGrammar, and Pydantic](https://slavadubrov.com/blog/2025/12/28/schema-guided-reasoning-vllm/). The schema makes the model write its analysis first and the number last. It guarantees the shape of the answer, but not a correct number, so a function that you can test makes the decision.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/diagrams/one-number.dark.svg">
  <img alt="The model fills four fields. Code does not read the three text fields. approve_discount gets max_discount_percent from the model, and the churn probability, cart value and margin directly from the two databases. It approves 15 and rejects 25." src="docs/diagrams/one-number.svg" width="840">
</picture>

## Try it without a model

You need [uv](https://docs.astral.sh/uv/) and Make.

```bash
make setup
make test
make data
```

The tests run the whole agent against a small local server that answers like vLLM. `make data` writes ten synthetic customers to `data/`. The agent asks for `user_102`, who has a cart of $200 and a margin of 20%.

## Run the agent

The agent needs a [vLLM](https://docs.vllm.ai/en/latest/getting_started/installation/gpu/) server on port 8000. Install vLLM in its own environment on a Linux computer with a GPU. This model is a 9.3 GB download:

```bash
vllm serve Qwen/Qwen3.5-4B \
    --port 8000 \
    --max-model-len 8192 \
    --default-chat-template-kwargs '{"enable_thinking": false}' \
    --structured-outputs-config.backend xgrammar
```

Then, in this repository:

```bash
make agent
```

```text
🤖 Processing: 'I want a discount or I'm leaving!' for user_102
📍 Routing decision: fetch_user_features
🔍 Fetching features for user_102...
   [Data] LTV: $1500.0 | Margin: 20.0%
🧠 Proposing Offer (Schema Enforced)...
   [Audit] Math: Cart $200 * 0.20 Margin = $40
   [Audit] Proposed Discount: 15.0%
   [Audit] Approved Discount: 15.00%

💬 Final Reply: Illustrative approved discount: 15.00%. No coupon has been issued.
```

The model writes the routing decision, the math and the proposal, so they can change from run to run. The approved discount and the reply come from code.

**Without a GPU**, start a smaller model in the CPU image of vLLM (Intel, AMD and ARM, also in Docker on a Mac). The answers are slow. This command follows the [vLLM documentation](https://docs.vllm.ai/en/latest/getting_started/installation/cpu/) and is not tested with this demo:

```bash
docker run --rm --shm-size=4g -p 8000:8000 \
    --security-opt seccomp=unconfined --cap-add SYS_NICE \
    -v ~/.cache/huggingface:/root/.cache/huggingface \
    vllm/vllm-openai-cpu:latest Qwen/Qwen3.5-2B \
    --max-model-len 8192 \
    --default-chat-template-kwargs '{"enable_thinking": false}' \
    --structured-outputs-config.backend xgrammar
```

**With another server or model**, change `DEFAULT_API_BASE_URL` in [`sgr/config/constants.py`](sgr/config/constants.py). The agent asks the server for the model name.

## The policy

`approve_discount` in [`sgr/agent.py`](sgr/agent.py) rounds the proposal down to two digits and compares it with the margin and with 20 percent. For a customer who will probably stay, with a churn probability below 0.3, the limit is 5 percent. A proposal above the limit is rejected, not lowered, so you see in the output what the model wanted.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/diagrams/policy.dark.svg">
  <img alt="The code approves a discount up to the smaller of the cart margin and 20 percent. A proposal of 15 passes at a margin of 20 percent and fails at a margin of 10 percent. With a churn probability below 0.3 the limit is 5 percent." src="docs/diagrams/policy.svg" width="840">
</picture>

An answer that is cut off, refused or empty raises a `ValueError` before anything is parsed. The agent does not retry and never issues a coupon.

## Where to look

| File | What it holds |
| --- | --- |
| [`sgr/models/schemas.py`](sgr/models/schemas.py) | `RouterSchema` (fetch data or answer directly) and `PricingLogic` (analysis, then the number) |
| [`sgr/utils/llm_client.py`](sgr/utils/llm_client.py) | The request with `structured_outputs`, and `completed_content`, which rejects incomplete answers |
| [`sgr/agent.py`](sgr/agent.py) | Two model calls, the data between them, and the policy |
| [`sgr/prompts/pricing.py`](sgr/prompts/pricing.py) | The policy as the model reads it |

## Development

`make help` lists all targets. `make check` runs Ruff, Pyrefly, Skylos and the tests. The code runs on Python 3.12 and later, and uv installs 3.14 by default.

License: [MIT](LICENSE).
