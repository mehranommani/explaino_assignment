"""Azure OpenAI (GPT-4o) adapter."""

import base64
import json
from typing import Any

import jsonschema
from openai import AzureOpenAI, BadRequestError, OpenAIError

from kg.config import Settings
from kg.llm.base import ImageInput, LLMError, LLMTruncated, task_settings


def _with_images(messages: list[dict[str, Any]], images: list[ImageInput] | None):
    if not images:
        return messages
    parts = [
        {"type": "image_url", "image_url": {"url": f"data:{i.mime};base64,{base64.b64encode(i.data).decode()}"}}
        for i in images
    ]
    out = [dict(m) for m in messages]
    for m in reversed(out):
        if m["role"] == "user":
            text = m["content"] if isinstance(m["content"], str) else ""
            m["content"] = [{"type": "text", "text": text}, *parts]
            return out
    out.append({"role": "user", "content": parts})
    return out


class AzureOpenAIProvider:
    def __init__(self, settings: Settings, client: AzureOpenAI | None = None):
        self._deployment = settings.azure_openai_deployment
        self._client = client or AzureOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version,
            max_retries=8,  # the SDK backs off and honours retry-after; parallel chunks hit rate limits
        )
        # Set once the deployment rejects json_schema output; then we validate in code.
        self.structured_outputs: bool | None = None

    def _chat(self, task: str, messages: list[dict[str, Any]], **extra: Any) -> str:
        cfg = task_settings(task)
        try:
            resp = self._client.chat.completions.create(
                model=self._deployment,
                messages=messages,
                temperature=cfg.temperature,
                max_completion_tokens=cfg.max_tokens,
                **extra,
            )
        except BadRequestError:
            raise
        except OpenAIError as err:
            raise LLMError(f"LLM call failed: {type(err).__name__}") from None
        choice = resp.choices[0]
        if getattr(choice, "finish_reason", None) == "length":
            raise LLMTruncated(f"LLM output was cut off at {cfg.max_tokens} tokens")
        return choice.message.content or ""

    def complete_text(self, task: str, messages: list[dict[str, Any]]) -> str:
        try:
            return self._chat(task, messages)
        except BadRequestError as err:
            raise LLMError(f"LLM rejected the request: {err.code}") from None

    def complete_json(self, task, messages, schema, images=None):
        msgs = _with_images(messages, images)
        if self.structured_outputs is not False:
            fmt = {
                "type": "json_schema",
                "json_schema": {"name": "result", "schema": schema, "strict": True},
            }
            try:
                out = json.loads(self._chat(task, msgs, response_format=fmt))
                self.structured_outputs = True
                return out
            except BadRequestError:
                self.structured_outputs = False
            except json.JSONDecodeError:
                raise LLMError("LLM returned invalid JSON") from None
        return self._json_mode(task, msgs, schema)

    def _json_mode(self, task, msgs, schema):
        hint = {"role": "system", "content": "Reply with one JSON object only, matching this JSON schema:\n"
                + json.dumps(schema)}
        last = "no output"
        for _ in range(2):
            try:
                text = self._chat(task, [hint, *msgs], response_format={"type": "json_object"})
            except BadRequestError as err:
                raise LLMError(f"LLM rejected the request: {err.code}") from None
            try:
                out = json.loads(text)
                jsonschema.validate(out, schema)
                return out
            except (json.JSONDecodeError, jsonschema.ValidationError) as err:
                last = type(err).__name__
        raise LLMError(f"LLM output invalid after retry ({last})")
