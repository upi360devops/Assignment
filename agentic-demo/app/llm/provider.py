from app.config import settings
from app.llm.base import LLMProvider
from app.llm.claude import ClaudeLLMProvider
from app.llm.gemini import GeminiLLMProvider
from app.llm.mock import MockLLMProvider
from app.llm.ollama import OllamaLLMProvider
from app.llm.openai import OpenAILLMProvider


def get_llm_provider(timeout_seconds: float | None = None) -> LLMProvider:
    mode = settings.llm_mode.strip().lower()
    if mode == "mock":
        return MockLLMProvider()
    if mode == "ollama":
        return OllamaLLMProvider(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            timeout_seconds=timeout_seconds or 300,
        )
    if mode == "openai":
        api_key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else ""
        return OpenAILLMProvider(
            api_key=api_key,
            base_url=settings.openai_base_url,
            model=settings.openai_model,
            timeout_seconds=timeout_seconds or 300,
        )
    if mode == "gemini":
        api_key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else ""
        return GeminiLLMProvider(
            api_key=api_key,
            base_url=settings.gemini_base_url,
            model=settings.gemini_model,
            timeout_seconds=timeout_seconds or 300,
        )
    if mode in {"claude", "anthropic"}:
        api_key = (
            settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else ""
        )
        return ClaudeLLMProvider(
            api_key=api_key,
            base_url=settings.anthropic_base_url,
            model=settings.anthropic_model,
            max_tokens=settings.anthropic_max_tokens,
            timeout_seconds=timeout_seconds or 300,
        )

    raise ValueError(f"Unsupported LLM_MODE: {settings.llm_mode}")
