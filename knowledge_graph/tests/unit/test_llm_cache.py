from kg.llm.base import ImageInput
from kg.llm.cache import CachingProvider
from kg.llm.fake import FakeProvider

MSG = [{"role": "user", "content": "hi"}]
SCHEMA = {"type": "object"}


def test_second_identical_call_is_served_from_cache(tmp_path):  # T-LLM-06
    fake = FakeProvider(json_reply={"a": 1}, text_reply="hello")
    llm = CachingProvider(fake, tmp_path)
    assert llm.complete_json("extract", MSG, SCHEMA) == {"a": 1}
    assert llm.complete_json("extract", MSG, SCHEMA) == {"a": 1}
    assert llm.complete_text("answer", MSG) == "hello"
    assert llm.complete_text("answer", MSG) == "hello"
    assert fake.calls == 2


def test_cache_survives_restart(tmp_path):
    CachingProvider(FakeProvider(json_reply={"a": 1}), tmp_path).complete_json("t", MSG, SCHEMA)
    fake = FakeProvider(json_reply={"a": 2})
    assert CachingProvider(fake, tmp_path).complete_json("t", MSG, SCHEMA) == {"a": 1}
    assert fake.calls == 0


def test_different_input_task_image_or_model_is_a_miss(tmp_path):
    fake = FakeProvider(json_reply={})
    llm = CachingProvider(fake, tmp_path, salt="m1")
    llm.complete_json("t", MSG, SCHEMA)
    llm.complete_json("other", MSG, SCHEMA)
    llm.complete_json("t", [{"role": "user", "content": "x"}], SCHEMA)
    llm.complete_json("t", MSG, SCHEMA, [ImageInput(b"img1")])
    llm.complete_json("t", MSG, SCHEMA, [ImageInput(b"img2")])
    CachingProvider(fake, tmp_path, salt="m2").complete_json("t", MSG, SCHEMA)
    assert fake.calls == 6
