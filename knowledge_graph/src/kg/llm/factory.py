from pathlib import Path

from kg.config import Settings
from kg.llm.azure_openai import AzureOpenAIProvider
from kg.llm.base import LLMProvider
from kg.llm.cache import CachingProvider


def build_provider(settings: Settings) -> LLMProvider:
    return CachingProvider(
        AzureOpenAIProvider(settings), Path(settings.llm_cache_dir), salt=settings.azure_openai_deployment
    )
