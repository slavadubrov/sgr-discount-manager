"""Client for a vLLM server that fills a Pydantic schema.

vLLM's structured outputs constrain the JSON shape during generation. The backend, for example
XGrammar, is set on the server with `--structured-outputs-config.backend`. This client checks that
the answer is complete and validates it. `sgr.agent.approve_discount` applies the discount policy.
"""

import json
from typing import TypeVar

from openai import OpenAI
from pydantic import BaseModel

from ..config.constants import (
    DEFAULT_API_BASE_URL,
    DEFAULT_API_KEY,
    DEFAULT_TEMPERATURE,
    MAX_COMPLETION_TOKENS,
)

T = TypeVar("T", bound=BaseModel)


class NoModelServer(RuntimeError):
    """Something answers at the address, but it is not a vLLM server with a model."""


def completed_content(completion) -> str:
    """Reject incomplete, refused, or empty results before JSON validation."""
    if not completion.choices:
        raise ValueError("No completion returned")
    choice = completion.choices[0]
    if choice.finish_reason != "stop" or getattr(choice.message, "refusal", None):
        raise ValueError("Completion was not successful")
    content = choice.message.content
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Completion has no content")
    return content


class LLMClient:
    def __init__(
        self, base_url: str = DEFAULT_API_BASE_URL, api_key: str = DEFAULT_API_KEY
    ) -> None:
        self.client = OpenAI(base_url=base_url, api_key=api_key)
        self.model = self._served_model()

    def _served_model(self) -> str:
        """Ask the server which model it runs, so the name is set in one place only."""
        response = self.client.models.with_raw_response.list()
        try:
            return response.http_response.json()["data"][0]["id"]
        except (ValueError, LookupError, TypeError) as error:
            raise NoModelServer("another program uses this port, or no model is loaded") from error

    def run_sgr(self, messages: list[dict], schema_class: type[T]) -> T:
        """Let the model fill `schema_class`. The first message must be the system message.

        Raises ValueError if the answer is incomplete, refused or empty, and Pydantic's
        ValidationError if it does not match the schema.
        """
        schema_dict = schema_class.model_json_schema()

        # Add the schema to the system message, so the model knows the fields.
        system, *rest = messages
        schema_json = json.dumps(schema_dict, indent=2)
        content = f"{system['content']}\n\nRespond with JSON matching this schema:\n{schema_json}"

        # https://docs.vllm.ai/en/latest/features/structured_outputs/
        completion = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": content}, *rest],
            temperature=DEFAULT_TEMPERATURE,
            max_completion_tokens=MAX_COMPLETION_TOKENS,
            extra_body={"structured_outputs": {"json": schema_dict}},
        )

        return schema_class.model_validate_json(completed_content(completion))
