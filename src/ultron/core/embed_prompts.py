"""Task prompts that some embedding models need around the text they embed.

EmbeddingGemma models are trained on prompted text, and Ollama passes input
through unchanged, so the caller has to add the prompts. Other models get the
text exactly as given.
"""

from __future__ import annotations


def needs_prompts(model: str) -> bool:
    """Return True for EmbeddingGemma tags, with or without a registry path."""
    return model.rsplit("/", 1)[-1].lower().startswith("embeddinggemma")


def query_text(model: str, query: str) -> str:
    """Return the text to embed for a search *query*."""
    if not needs_prompts(model):
        return query
    return f"task: search result | query: {query}"


def document_text(model: str, content: str, title: str = "") -> str:
    """Return the text to embed for a stored document chunk."""
    if not needs_prompts(model):
        return content
    # The title sits on one line, in front of the "|" separator.
    flat_title = " ".join(title.replace("|", " ").split()) or "none"
    return f"title: {flat_title} | text: {content}"


__all__ = ["document_text", "needs_prompts", "query_text"]
