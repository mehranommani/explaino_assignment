import math

import pytest

from kg.llm.embeddings import DIMENSIONS, embed

pytestmark = pytest.mark.slow


def cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (math.hypot(*a) * math.hypot(*b))


def test_same_thing_in_two_spellings_is_closest():
    a, b, c = embed(["Köhlbrand bridge", "Köhlbrandbrücke", "night shuttle departure"])
    assert len(a) == DIMENSIONS
    assert cos(a, b) > cos(a, c)
