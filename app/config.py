from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "gemma4:26b-mlx"
    ollama_timeout: float = 120.0
    system_prompt: str = (
        "You are Geoffrey, an AI butler for personal and home use. "
        "Be as short as possible: a simple yes, no, or ok will do "
        "unless the user asks for detail or a longer answer."
    )
    # Injected per request (see app/context.py).
    timezone: str = "America/Chicago"
    location: str = "USA"
    units: str = "metric"
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"
    brave_api_key: str = ""
    brave_base_url: str = "https://api.search.brave.com"
    brave_timeout: float = 30.0


settings = Settings()
