"""Pydantic models as the single definition of an LLM output: schema out, validated object back."""

from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from kg.llm.base import ImageInput, LLMError, LLMProvider

M = TypeVar("M", bound=BaseModel)


def _fix(node: Any) -> None:
    if isinstance(node, list):
        for item in node:
            _fix(item)
        return
    if not isinstance(node, dict):
        return
    node.pop("default", None)
    node.pop("title", None)
    props = node.get("properties")
    if isinstance(props, dict):
        node["required"] = list(props)  # strict mode: every field required; optional = nullable
        node["additionalProperties"] = False
        for sub in props.values():
            _fix(sub)
    for key, value in node.items():
        if key != "properties":
            _fix(value)


def strict_schema(model: type[BaseModel]) -> dict[str, Any]:
    """The JSON schema in the form OpenAI structured outputs accept: all fields required,
    no extra fields, no defaults."""
    schema = model.model_json_schema()
    _fix(schema)
    return schema


def complete_model(provider: LLMProvider, task: str, messages: list[dict[str, Any]], model: type[M],
                   images: list[ImageInput] | None = None) -> M:
    out = provider.complete_json(task, messages, strict_schema(model), images)
    try:
        return model.model_validate(out)
    except ValidationError as err:
        fields = sorted({".".join(str(p) for p in e["loc"]) for e in err.errors()})
        raise LLMError(f"LLM output does not match {model.__name__}: {', '.join(fields)}") from None
