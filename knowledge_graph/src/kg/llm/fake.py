"""Deterministic provider for tests: no network, counts calls."""

from collections.abc import Callable
from typing import Any

from kg.llm.base import ImageInput


class FakeProvider:
    def __init__(self, json_reply: Callable[..., dict] | dict | None = None,
                 text_reply: Callable[..., str] | str = ""):
        self._json = json_reply if json_reply is not None else {}
        self._text = text_reply
        self.calls = 0

    def complete_json(self, task: str, messages: list[dict[str, Any]], schema: dict[str, Any],
                      images: list[ImageInput] | None = None) -> dict[str, Any]:
        self.calls += 1
        return self._json(task, messages, schema) if callable(self._json) else self._json

    def complete_text(self, task: str, messages: list[dict[str, Any]]) -> str:
        self.calls += 1
        return self._text(task, messages) if callable(self._text) else self._text
