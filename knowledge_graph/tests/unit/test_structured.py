import pytest
from pydantic import BaseModel

from kg.ingest.schemas import ChunkExtraction
from kg.llm.base import LLMError
from kg.llm.fake import FakeProvider
from kg.llm.structured import complete_model, strict_schema


class Inner(BaseModel):
    title: str  # a field named "title" must survive
    note: str | None = None


class Outer(BaseModel):
    items: list[Inner]
    count: int = 0


def test_strict_schema_requires_every_field_forbids_extras_and_drops_defaults():
    s = strict_schema(Outer)
    inner = s["$defs"]["Inner"]
    assert s["required"] == ["items", "count"] and s["additionalProperties"] is False
    assert inner["required"] == ["title", "note"] and inner["additionalProperties"] is False
    assert "title" in inner["properties"] and "default" not in inner["properties"]["note"]
    assert "default" not in s["properties"]["count"] and "title" not in s["properties"]["count"]


def test_extraction_schema_is_strict_everywhere():
    def objects(node):
        if isinstance(node, dict):
            if "properties" in node:
                yield node
            for v in node.values():
                yield from objects(v)
        elif isinstance(node, list):
            for v in node:
                yield from objects(v)

    for obj in objects(strict_schema(ChunkExtraction)):
        assert obj["additionalProperties"] is False and obj["required"] == list(obj["properties"])


def test_complete_model_returns_a_validated_object():
    llm = FakeProvider(json_reply={"items": [{"title": "a", "note": None}], "count": 2})
    out = complete_model(llm, "t", [], Outer)
    assert out.items[0].title == "a" and out.count == 2


def test_complete_model_names_the_bad_fields_only():
    llm = FakeProvider(json_reply={"items": [{"title": 5}], "count": "secret-looking-value"})
    with pytest.raises(LLMError) as exc:
        complete_model(llm, "t", [], Outer)
    assert "items.0.title" in str(exc.value) and "secret-looking-value" not in str(exc.value)
