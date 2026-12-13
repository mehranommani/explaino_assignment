"""Smoke tests against the real deployment (costs a few cents). Run: pytest -m e2e"""

import struct
import zlib

import pytest

from kg.config import get_settings
from kg.llm.azure_openai import AzureOpenAIProvider
from kg.llm.base import ImageInput

pytestmark = pytest.mark.e2e

SCHEMA = {"type": "object", "properties": {"capital": {"type": "string"}},
          "required": ["capital"], "additionalProperties": False}


@pytest.fixture(scope="module")
def llm():
    return AzureOpenAIProvider(get_settings())


def _red_png(size=64) -> bytes:
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    row = b"\x00" + b"\xff\x00\x00" * size
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(row * size)) + chunk(b"IEND", b""))


def test_plain_call(llm):  # T-LLM-01
    out = llm.complete_text("answer", [{"role": "user", "content": "Reply with the single word: pong"}])
    assert "pong" in out.lower()


def test_structured_output(llm):  # T-LLM-02
    out = llm.complete_json("extract", [{"role": "user", "content": "Capital of Germany?"}], SCHEMA)
    assert out["capital"] == "Berlin"
    print("structured_outputs supported:", llm.structured_outputs)


def test_image_input(llm):  # T-LLM-03
    schema = {"type": "object", "properties": {"color": {"type": "string"}},
              "required": ["color"], "additionalProperties": False}
    out = llm.complete_json("extract", [{"role": "user", "content": "Dominant colour of the image, one word, English."}],
                            schema, [ImageInput(_red_png())])
    assert out["color"].lower() == "red"
