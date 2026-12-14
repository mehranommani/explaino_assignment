import json
from types import SimpleNamespace

import pytest
from openai import BadRequestError

from kg.config import Settings
from kg.llm.azure_openai import AzureOpenAIProvider
from kg.llm.base import ImageInput, LLMError, LLMTruncated

SCHEMA = {"type": "object", "properties": {"n": {"type": "integer"}},
          "required": ["n"], "additionalProperties": False}
MSG = [{"role": "user", "content": "give n"}]


def _settings():
    return Settings(azure_openai_endpoint="https://x.invalid", azure_openai_api_key="k",
                    azure_openai_deployment="dep", azure_openai_api_version="v", neo4j_password="p")


def _reply(text, finish="stop"):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish)])


def _bad_request():
    import httpx

    req = httpx.Request("POST", "https://x.invalid")
    return BadRequestError("no", response=httpx.Response(400, request=req), body=None)


class FakeClient:
    """Mimics client.chat.completions.create with a scripted list of results."""

    def __init__(self, script):
        self.script, self.requests = list(script), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.requests.append(kw)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return _reply(*item) if isinstance(item, tuple) else _reply(item)


def test_structured_output_path():
    client = FakeClient([json.dumps({"n": 1})])
    p = AzureOpenAIProvider(_settings(), client)
    assert p.complete_json("extract", MSG, SCHEMA) == {"n": 1}
    assert client.requests[0]["response_format"]["type"] == "json_schema"
    assert p.structured_outputs is True


def test_falls_back_to_json_mode_and_remembers():
    client = FakeClient([_bad_request(), '{"n": 2}', '{"n": 3}'])
    p = AzureOpenAIProvider(_settings(), client)
    assert p.complete_json("extract", MSG, SCHEMA) == {"n": 2}
    assert p.structured_outputs is False
    assert p.complete_json("extract", MSG, SCHEMA) == {"n": 3}
    assert [r["response_format"]["type"] for r in client.requests] == ["json_schema", "json_object", "json_object"]


def test_fallback_validates_and_retries_once():
    client = FakeClient([_bad_request(), '{"n": "x"}', '{"n": 5}'])
    assert AzureOpenAIProvider(_settings(), client).complete_json("t", MSG, SCHEMA) == {"n": 5}


def test_invalid_output_after_retry_raises():
    client = FakeClient([_bad_request(), "not json", '{"n": "x"}'])
    with pytest.raises(LLMError):
        AzureOpenAIProvider(_settings(), client).complete_json("t", MSG, SCHEMA)


def test_image_is_sent_as_data_url_on_last_user_message():
    client = FakeClient(['{"n": 1}'])
    AzureOpenAIProvider(_settings(), client).complete_json("t", MSG, SCHEMA, [ImageInput(b"\x89PNG")])
    content = client.requests[0]["messages"][-1]["content"]
    assert content[0] == {"type": "text", "text": "give n"}
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")


def test_an_answer_cut_off_at_the_token_limit_is_reported_as_truncated_not_as_bad_json():  # T-GATE-15
    client = FakeClient([('{"n": ', "length")])
    with pytest.raises(LLMTruncated):
        AzureOpenAIProvider(_settings(), client).complete_json("extract", MSG, SCHEMA)
