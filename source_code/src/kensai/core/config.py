from pydantic_settings import BaseSettings, SettingsConfigDict

from kensai.libraries.llm import LlmProvider


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_provider: LlmProvider = LlmProvider.QWEN

    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    qwen_base_url: str = "http://qwen:11434/v1"
    qwen_model: str = "qwen2.5vl:7b"

    output_dir: str = "/app/output"

    default_temperature: float = 0.1
    default_max_tokens: int = 4096


settings = Settings()
