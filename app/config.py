from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "gemma4:26b-mlx"
    ollama_timeout: float = 120.0
    system_prompt: str = "You are a helpful assistant. Reply concisely."
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"
    brave_api_key: str = ""
    brave_base_url: str = "https://api.search.brave.com"
    brave_timeout: float = 30.0


settings = Settings()
