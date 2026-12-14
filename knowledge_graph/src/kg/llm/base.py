"""Provider interface: the rest of the code never imports a vendor SDK (ADR 0012)."""

from dataclasses import dataclass
from typing import Any, Protocol


class LLMError(RuntimeError):
    """Provider failure or output that stays invalid after a retry."""


class LLMTruncated(LLMError):
    """The answer hit the token limit and is cut off, so it cannot be parsed."""


@dataclass(frozen=True)
class ImageInput:
    data: bytes
    mime: str = "image/png"


@dataclass(frozen=True)
class TaskSettings:
    temperature: float = 0.0
    max_tokens: int = 4096


# Extraction and classification must be repeatable; answers may read more naturally.
DEFAULT_TASKS: dict[str, TaskSettings] = {
    "extract": TaskSettings(0.0, 8192),
    "resolve": TaskSettings(0.0, 2048),
    "understand": TaskSettings(0.0, 1024),
    "answer": TaskSettings(0.2, 2048),
}


def task_settings(task: str) -> TaskSettings:
    return DEFAULT_TASKS.get(task, TaskSettings())


class LLMProvider(Protocol):
    def complete_json(
        self,
        task: str,
        messages: list[dict[str, Any]],
        schema: dict[str, Any],
        images: list[ImageInput] | None = None,
    ) -> dict[str, Any]: ...

    def complete_text(self, task: str, messages: list[dict[str, Any]]) -> str: ...
