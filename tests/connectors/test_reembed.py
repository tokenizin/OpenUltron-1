"""Changing the embedding model: search stays honest and reembed catches up."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Iterator, Optional

import numpy as np
import pytest

from ultron.connectors import embeddings, reembed
from ultron.connectors.hybrid_search import HybridSearch
from ultron.connectors.store import KnowledgeStore

NEW = "ollama:embeddinggemma-2:740m+prompts"


class _Embedder:
    """Returns one fixed vector; fails for any text containing a marker."""

    def __init__(self, version: str = NEW, fail_on: str = "\0") -> None:
        self.model_version = version
        self._fail_on = fail_on
        self.seen: list[tuple[str, str]] = []

    def embed(self, text: str, *, title: str = "") -> Optional[bytes]:
        self.seen.append((title, text))
        if self._fail_on in text:
            return None
        return np.asarray([1.0, 0.0], dtype=np.float32).tobytes()

    def embed_query(self, query: str) -> Optional[bytes]:
        return self.embed(query)


@pytest.fixture()
def store(tmp_path: Path) -> Iterator[KnowledgeStore]:
    with KnowledgeStore(tmp_path / "knowledge.db") as s:
        yield s


def _add(store: KnowledgeStore, doc: str, content: str, version: str = "") -> str:
    # Same size as the new model's vectors, so only the version tells them apart.
    old = np.asarray([1.0, 0.0], dtype=np.float32).tobytes()
    return store.store(
        content,
        source="gmail",
        source_id=doc,
        doc_id=doc,
        title=f"Title {doc}",
        embedding=old if version else None,
        embedding_model_version=version,
    )


def _versions(store: KnowledgeStore) -> dict[str, str]:
    rows = store._conn.execute(
        "SELECT doc_id, embedding_model_version FROM knowledge_chunks"
    )
    return {r[0]: r[1] for r in rows}


def test_search_ignores_same_size_vectors_from_another_model(
    store: KnowledgeStore,
) -> None:
    _add(store, "old", "alpha", "ollama:nomic-embed-text")
    new = _add(store, "new", "beta", NEW)

    hits = HybridSearch(store, _Embedder()).search("unrelated words")  # type: ignore[arg-type]

    assert [h.chunk_id for h in hits] == [new]


def test_search_warns_and_uses_keywords_when_all_vectors_are_old(
    store: KnowledgeStore, caplog: pytest.LogCaptureFixture
) -> None:
    old = _add(store, "old", "alpha", "ollama:bge-m3")

    with caplog.at_level(logging.WARNING):
        hits = HybridSearch(store, _Embedder()).search("alpha")  # type: ignore[arg-type]

    assert [h.chunk_id for h in hits] == [old]
    assert "ollama:bge-m3" in caplog.text
    assert "ultron.connectors.reembed" in caplog.text


def test_reembed_updates_old_and_missing_vectors_only(store: KnowledgeStore) -> None:
    _add(store, "old", "alpha", "ollama:bge-m3")
    _add(store, "none", "beta")
    _add(store, "current", "gamma", NEW)
    embedder: Any = _Embedder()

    result = reembed.reembed(store, embedder)

    assert (result.updated, result.failed, result.stopped) == (2, 0, False)
    assert set(_versions(store).values()) == {NEW}
    assert embedder.seen == [("Title old", "alpha"), ("Title none", "beta")]
    assert reembed.count_outdated(store, NEW) == 0
    for row in store._conn.execute("SELECT metadata FROM knowledge_chunks"):
        assert json.loads(row[0])["embedding_model_version"] == NEW
    # The text index still finds the rewritten rows, once each.
    assert len(store.retrieve("alpha")) == 1


def test_reembed_spans_batches(store: KnowledgeStore) -> None:
    total = reembed._BATCH_SIZE * 2 + 1
    for i in range(total):
        _add(store, f"d{i}", f"text {i}", "ollama:bge-m3")

    assert reembed.reembed(store, _Embedder()).updated == total  # type: ignore[arg-type]


def test_reembed_skips_a_bad_chunk_and_can_be_rerun(store: KnowledgeStore) -> None:
    _add(store, "bad", "BAD", "ollama:bge-m3")
    _add(store, "good", "fine", "ollama:bge-m3")

    result = reembed.reembed(store, _Embedder(fail_on="BAD"))  # type: ignore[arg-type]

    assert (result.updated, result.failed, result.stopped) == (1, 1, False)
    assert _versions(store) == {"bad": "ollama:bge-m3", "good": NEW}
    assert reembed.reembed(store, _Embedder()).updated == 1  # type: ignore[arg-type]


def test_reembed_stops_when_the_server_is_gone(store: KnowledgeStore) -> None:
    _add(store, "first", "fine", "ollama:bge-m3")
    for i in range(20):
        _add(store, f"d{i}", f"BAD {i}", "ollama:bge-m3")

    result = reembed.reembed(store, _Embedder(fail_on="BAD"))  # type: ignore[arg-type]

    assert result.stopped
    assert result.failed == reembed._MAX_CONSECUTIVE_FAILURES
    assert result.updated == 1  # work done before the failure is kept


def test_command_line(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    db = str(tmp_path / "knowledge.db")
    with KnowledgeStore(db) as s:
        _add(s, "old", "alpha", "ollama:bge-m3")
    monkeypatch.setenv("ULTRON_EMBED_MODEL", "embeddinggemma-2:740m")

    assert reembed.main(["--db", db, "--dry-run"]) == 0
    assert f"1 chunk(s) to embed with {NEW}" in capsys.readouterr().out

    cls = embeddings.OllamaEmbedder
    monkeypatch.setattr(cls, "is_available", lambda self: False)
    assert reembed.main(["--db", db]) == 1
    assert "nothing changed" in capsys.readouterr().err

    monkeypatch.setattr(cls, "is_available", lambda self: True)
    monkeypatch.setattr(cls, "_request", lambda self, text: b"\0\0\0\0")
    assert reembed.main(["--db", db]) == 0
    assert "1 embedded, 0 failed" in capsys.readouterr().out
    with KnowledgeStore(db) as s:
        assert _versions(s) == {"old": NEW}
