"""Re-embed stored knowledge chunks after the embedding model changes.

    python -m ultron.connectors.reembed --dry-run
    python -m ultron.connectors.reembed

A sync only revisits documents its connector returns again, and incremental
connectors skip anything older than the last sync. This walks the store itself,
so every chunk ends up with a vector from the configured model. Text is never
changed, each batch is committed, and a second run picks up where one stopped.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from typing import Optional, Sequence

from ultron.connectors.embeddings import OllamaEmbedder
from ultron.connectors.store import KnowledgeStore

_BATCH_SIZE = 32
_MAX_CONSECUTIVE_FAILURES = 5

_OUTDATED = (
    "deleted_at IS NULL AND trim(content) != '' "
    "AND (embedding IS NULL OR embedding_model_version != ?)"
)


@dataclass(slots=True)
class ReembedResult:
    """Outcome of one :func:`reembed` run."""

    updated: int = 0
    failed: int = 0
    stopped: bool = False


def count_outdated(store: KnowledgeStore, model_version: str) -> int:
    """Count live chunks without a vector from *model_version*."""
    return store._conn.execute(
        f"SELECT COUNT(*) FROM knowledge_chunks WHERE {_OUTDATED}", (model_version,)
    ).fetchone()[0]


def reembed(store: KnowledgeStore, embedder: OllamaEmbedder) -> ReembedResult:
    """Give every outdated chunk a vector from *embedder*.

    A chunk that fails keeps its old vector, which search ignores. Several
    failures in a row mean the server is gone, so the run stops.
    """
    version = embedder.model_version
    result = ReembedResult()
    in_a_row = 0
    last_rowid = 0
    while True:
        rows = store._conn.execute(
            "SELECT rowid, id, title, content FROM knowledge_chunks "
            f"WHERE rowid > ? AND {_OUTDATED} ORDER BY rowid LIMIT ?",
            (last_rowid, version, _BATCH_SIZE),
        ).fetchall()
        if not rows:
            return result
        last_rowid = rows[-1]["rowid"]

        # Embed first, write after: the database is only locked for the write.
        updates = []
        for row in rows:
            vector = embedder.embed(row["content"], title=row["title"])
            if vector is None:
                result.failed += 1
                in_a_row += 1
                if in_a_row >= _MAX_CONSECUTIVE_FAILURES:
                    result.stopped = True
                    break
                continue
            in_a_row = 0
            updates.append((vector, version, version, row["id"], row["content"]))

        with store._conn:
            cur = store._conn.executemany(
                "UPDATE knowledge_chunks SET embedding = ?, "
                "embedding_model_version = ?, "
                "metadata = json_set(metadata, '$.embedding_model_version', ?) "
                "WHERE id = ? AND content = ?",
                updates,
            )
        result.updated += max(cur.rowcount, 0)
        if result.stopped:
            return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Command-line entry point. Returns the process exit code."""
    parser = argparse.ArgumentParser(
        prog="python -m ultron.connectors.reembed",
        description="Re-embed stored knowledge with the configured model.",
    )
    parser.add_argument("--db", default="", help="knowledge.db path")
    parser.add_argument(
        "--dry-run", action="store_true", help="count outdated chunks and stop"
    )
    args = parser.parse_args(argv)

    embedder = OllamaEmbedder()
    with KnowledgeStore(args.db) as store:
        outdated = count_outdated(store, embedder.model_version)
        print(f"{outdated} chunk(s) to embed with {embedder.model_version}")
        if args.dry_run or not outdated:
            return 0
        if not embedder.is_available():
            print(
                f"{embedder.model} is not available at {embedder._host}; "
                "nothing changed.",
                file=sys.stderr,
            )
            return 1
        result = reembed(store, embedder)
        print(f"{result.updated} embedded, {result.failed} failed")
        if result.stopped:
            print("Stopped: the embedding server keeps failing.", file=sys.stderr)
        return 1 if result.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
