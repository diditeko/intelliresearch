"""
LLM Provider — centralized Claude instance factory with tiered routing.

Tiers:
    quality : claude-sonnet-4-5  — research, writer (synthesis-heavy)
    fast    : claude-haiku-4-5   — fact-checker, visualizer (fast + cheap)
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, Literal, Optional

from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic

load_dotenv()

logger = logging.getLogger(__name__)

Tier = Literal["quality", "fast"]

# Default model IDs per tier — overridable via env vars
DEFAULT_QUALITY_MODEL = "claude-sonnet-4-5-20250929"
DEFAULT_FAST_MODEL = "claude-haiku-4-5-20251001"


class LLMProvider:
    """
    Centralized LLM instance factory.

    Supports per-agent tiered routing so cheap/fast models handle deterministic
    sub-tasks (fact-check, visualization description) while the stronger model
    is reserved for synthesis and writing.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        self.api_key: Optional[str] = config.get("api_key") or os.getenv("claude_apikey")

        # Per-tier model selection (env overrideable)
        self.quality_model: str = (
            config.get("quality_model")
            or os.getenv("llm_model_quality")
            or os.getenv("llm_model")
            or DEFAULT_QUALITY_MODEL
        )
        self.fast_model: str = (
            config.get("fast_model")
            or os.getenv("llm_model_fast")
            or DEFAULT_FAST_MODEL
        )

        self.default_temperature: float = config.get("temperature", 0)

        if not self.api_key:
            raise ValueError(
                "Claude API key not found. Set 'claude_apikey' in .env or pass via config."
            )

        logger.info(
            f"LLMProvider ready — quality={self.quality_model}  fast={self.fast_model}"
        )

    # ------------------------------------------------------------------ API

    def get_llm(
        self,
        tier: Tier = "quality",
        temperature: Optional[float] = None,
        model: Optional[str] = None,
        max_tokens: int = 4096,
    ) -> ChatAnthropic:
        """
        Return a configured ChatAnthropic instance.

        Args:
            tier: "quality" (Sonnet) or "fast" (Haiku). Ignored if *model* is set.
            temperature: Override default temperature.
            model: Explicit model ID, bypasses tier selection.
            max_tokens: Upper bound on output tokens (capped per-agent for speed).
        """
        resolved_model = model or (
            self.fast_model if tier == "fast" else self.quality_model
        )

        return ChatAnthropic(
            model=resolved_model,
            api_key=self.api_key,
            temperature=temperature if temperature is not None else self.default_temperature,
            max_tokens=max_tokens,
        )

    def get_streaming_llm(self, **kwargs: Any) -> ChatAnthropic:
        """Return an LLM configured for streaming (same API as get_llm)."""
        return self.get_llm(**kwargs)

    # ------------------------------------------------------- Backwards compat

    @property
    def default_model(self) -> str:
        """Kept for any legacy caller; resolves to the quality model."""
        return self.quality_model
