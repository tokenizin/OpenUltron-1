"""Tests for the prompts some embedding models need."""

from __future__ import annotations

import pytest

from ultron.core.embed_prompts import document_text, needs_prompts, query_text

GEMMA = "embeddinggemma-2:740m"


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        (GEMMA, True),
        ("embeddinggemma", True),
        ("library/EmbeddingGemma-2:740m", True),
        ("bge-m3", False),
        ("nomic-embed-text:latest", False),
        ("gemma4:26b", False),
    ],
)
def test_needs_prompts(model: str, expected: bool) -> None:
    assert needs_prompts(model) is expected


def test_gemma_prompts() -> None:
    assert query_text(GEMMA, "who?") == "task: search result | query: who?"
    assert document_text(GEMMA, "Body") == "title: none | text: Body"
    assert document_text(GEMMA, "Body", "Q3 plan") == "title: Q3 plan | text: Body"


def test_title_cannot_break_the_prompt() -> None:
    text = document_text(GEMMA, "Body", " a |\n b ")
    assert text == "title: a b | text: Body"


def test_other_models_get_the_text_unchanged() -> None:
    assert query_text("bge-m3", "who?") == "who?"
    assert document_text("bge-m3", "Body", "Q3 plan") == "Body"
