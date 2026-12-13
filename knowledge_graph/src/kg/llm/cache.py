"""Disk cache around any provider: the same input never costs a second call."""

import hashlib
import json
from pathlib import Path
from typing import Any

from kg.llm.base import ImageInput, LLMProvider


class CachingProvider:
    def __init__(self, inner: LLMProvider, cache_dir: Path, salt: str = ""):
        self._inner = inner
        self._dir = cache_dir
        self._salt = salt  # e.g. deployment name: another model must not reuse answers
        self._dir.mkdir(parents=True, exist_ok=True)

    def _key(self, kind: str, task: str, messages, schema=None, images=None) -> Path:
        h = hashlib.sha256()
        payload = [self._salt, kind, task, messages, schema]
        h.update(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode())
        for img in images or []:
            h.update(hashlib.sha256(img.data).digest())
        return self._dir / f"{h.hexdigest()}.json"

    def _cached(self, path: Path, compute):
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))["value"]
        value = compute()
        path.write_text(json.dumps({"value": value}, ensure_ascii=False), encoding="utf-8")
        return value

    def complete_json(self, task: str, messages: list[dict[str, Any]], schema: dict[str, Any],
                      images: list[ImageInput] | None = None) -> dict[str, Any]:
        path = self._key("json", task, messages, schema, images)
        return self._cached(path, lambda: self._inner.complete_json(task, messages, schema, images))

    def complete_text(self, task: str, messages: list[dict[str, Any]]) -> str:
        path = self._key("text", task, messages)
        return self._cached(path, lambda: self._inner.complete_text(task, messages))
