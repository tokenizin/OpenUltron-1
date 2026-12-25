"""Tests for ultron.connectors.embeddings.default_embedder."""

from __future__ import annotations

import pytest

from ultron.connectors import embeddings


def test_default_embedder_returns_instance_when_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(embeddings.OllamaEmbedder, "is_available", lambda self: True)
    emb = embeddings.default_embedder()
    assert isinstance(emb, embeddings.OllamaEmbedder)
    assert emb.model_version == f"ollama:{embeddings.DEFAULT_EMBED_MODEL}"


def test_default_embedder_returns_none_when_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(embeddings.OllamaEmbedder, "is_available", lambda self: False)
    assert embeddings.default_embedder() is None


def test_embedder_host_precedence(monkeypatch: pytest.MonkeyPatch) -> None:
    """Explicit host > OLLAMA_HOST env > built-in default, like OllamaEngine."""
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    assert embeddings.OllamaEmbedder()._host == embeddings.DEFAULT_OLLAMA_HOST

    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:11434/")
    assert embeddings.OllamaEmbedder()._host == "http://127.0.0.1:11434"

    explicit = embeddings.OllamaEmbedder(host="http://gpu-box:11434")
    assert explicit._host == "http://gpu-box:11434"


def test_embed_env_overrides(monkeypatch):
    """ULTRON_EMBED_MODEL / ULTRON_EMBED_HOST steer both embedders; arguments win."""
    from ultron.connectors.embeddings import OllamaEmbedder as ConnectorEmbedder
    from ultron.tools.storage.embeddings import OllamaEmbedder as StorageEmbedder

    monkeypatch.setenv("ULTRON_EMBED_MODEL", "bge-m3")
    monkeypatch.setenv("ULTRON_EMBED_HOST", "http://embed.local:11434/")
    monkeypatch.setenv("OLLAMA_HOST", "https://remote.example")

    c = ConnectorEmbedder()
    assert c._model == "bge-m3" and c._host == "http://embed.local:11434"
    s = StorageEmbedder()
    assert s._model == "bge-m3" and s._base_url == "http://embed.local:11434"

    assert ConnectorEmbedder(model="x", host="http://h").model_version == "ollama:x"
    assert StorageEmbedder(model="y", base_url="http://h2")._model == "y"

    monkeypatch.delenv("ULTRON_EMBED_MODEL")
    monkeypatch.delenv("ULTRON_EMBED_HOST")
    assert ConnectorEmbedder()._host == "https://remote.example"
    assert ConnectorEmbedder()._model == "nomic-embed-text"
    assert StorageEmbedder()._base_url == "http://localhost:11434"


def test_prompted_model_gets_document_and_query_prompts(monkeypatch):
    """Both embedders send EmbeddingGemma's prompts, and mark the vectors."""
    from ultron.tools.storage.embeddings import OllamaEmbedder as StorageEmbedder

    model = "embeddinggemma-2:740m"
    sent: list[str] = []
    connector = embeddings.OllamaEmbedder(model=model)
    monkeypatch.setattr(connector, "_request", lambda text: sent.append(text) or b"")
    connector.embed("Body", title="Plan")
    connector.embed_query("who?")
    assert sent == ["title: Plan | text: Body", "task: search result | query: who?"]
    assert connector.model_version == f"ollama:{model}+prompts"

    sent.clear()
    storage = StorageEmbedder(model=model)
    monkeypatch.setattr(
        storage, "_embed_batch", lambda texts: sent.extend(texts) or [[1.0]]
    )
    storage.embed(["Body"])
    storage.embed_queries(["who?"])
    assert sent == ["title: none | text: Body", "task: search result | query: who?"]
