"""Settings read from the environment (.env locally, compose env in Docker)."""

from functools import lru_cache

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigError(RuntimeError):
    """Raised when required settings are missing."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    azure_openai_endpoint: str
    azure_openai_api_key: str
    azure_openai_deployment: str
    azure_openai_api_version: str

    llm_cache_dir: str = ".cache/llm"

    # Roles or groups that may read what the relevance gate dropped from a source.
    admin_roles: str = "Head of Logistics, Process Office"

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()  # type: ignore[call-arg]
    except ValidationError as err:
        # Names only: err.errors() would echo the offending input values.
        names = sorted(str(e["loc"][0]).upper() for e in err.errors())
        raise ConfigError(f"Missing or invalid settings: {', '.join(names)}") from None
