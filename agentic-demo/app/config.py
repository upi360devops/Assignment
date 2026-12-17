from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Agentic Software Engineering Demo"
    log_level: str = "INFO"
    allowed_hosts: str = "127.0.0.1,localhost,testserver"
    llm_mode: str = "claude"
    ollama_base_url: str = "http://192.168.1.111:11434"
    ollama_model: str = "qwen2.5-coder:7b-instruct"
    openai_api_key: SecretStr | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-5.6"
    gemini_api_key: SecretStr | None = None
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    gemini_model: str = "gemini-flash-latest"
    anthropic_api_key: SecretStr | None = None
    anthropic_base_url: str = "https://api.anthropic.com/v1"
    anthropic_model: str = "claude-sonnet-5"
    anthropic_max_tokens: int = 16384
    ai_implementation_timeout_seconds: float = 900.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_host_list(self) -> list[str]:
        """Return normalized hosts for Starlette's host-header protection."""
        hosts = [host.strip() for host in self.allowed_hosts.split(",") if host.strip()]
        return hosts or ["127.0.0.1", "localhost", "testserver"]


settings = Settings()
