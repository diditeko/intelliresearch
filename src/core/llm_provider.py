import os
import logging
from typing import Optional, Dict, Any

from langchain_anthropic import ChatAnthropic
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class LLMProvider:
    """
    Centralized LLM instance management.

    Provides configured ChatAnthropic instances from environment variables,
    avoiding scattered hardcoded API key references across the codebase.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        self.api_key = config.get("api_key") or os.getenv("claude_apikey")
        self.default_model = config.get("model") or os.getenv("llm_model", "claude-sonnet-4-5-20250929")
        self.default_temperature = config.get("temperature", 0)

        if not self.api_key:
            raise ValueError("Claude API key not found. Set 'claude_apikey' in .env or pass via config.")

        logger.info(f"LLMProvider initialized (model={self.default_model})")

    def get_llm(
        self,
        temperature: Optional[float] = None,
        model: Optional[str] = None,
        max_tokens: int = 4096,
    ) -> ChatAnthropic:
        """
        Return a configured ChatAnthropic instance.

        Args:
            temperature: Override default temperature
            model: Override default model
            max_tokens: Maximum output tokens

        Returns:
            ChatAnthropic instance
        """
        return ChatAnthropic(
            model=model or self.default_model,
            api_key=self.api_key,
            temperature=temperature if temperature is not None else self.default_temperature,
            max_tokens=max_tokens,
        )

    def get_streaming_llm(self, **kwargs) -> ChatAnthropic:
        """Return an LLM instance configured for streaming."""
        llm = self.get_llm(**kwargs)
        return llm
