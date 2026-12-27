"""Prompt templates for the SGR discount manager."""

from .pricing import ASSISTANT_FETCH_MESSAGE, build_pricing_context_prompt
from .routing import build_routing_prompt

__all__ = [
    "ASSISTANT_FETCH_MESSAGE",
    "build_pricing_context_prompt",
    "build_routing_prompt",
]
