"""Durable Brain libraries and exact source passages."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from contextlib import closing, contextmanager
from pathlib import Path
from uuid import uuid4

from .ingest import MAX_SOURCE_BYTES, public_source_url


MAX_DOCUMENTS = 250
MAX_LIBRARY_BYTES = 12 * MAX_SOURCE_BYTES
MAX_PASSAGE_CHARS = 1_000
MAX_QUERY_CHARS = 600
MAX_HITS = 12
WORD = re.compile(r"[^\W_]+", re.UNICODE)
ID = re.compile(r"[a-f0-9]{32}")
MARKER = re.compile(r"^BrainPassage:([a-f0-9]{32})(?:\r?\n|\s|$)")
SCHEMA = """
CREATE TABLE IF NOT EXISTS libraries (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL COLLATE NOCASE UNIQUE,
  generation INTEGER NOT NULL DEFAULT 0,
  indexed_generation INTEGER NOT NULL DEFAULT -1
);
CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY,
  library TEXT NOT NULL REFERENCES libraries(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  url TEXT,
  fingerprint TEXT NOT NULL,
  UNIQUE (library, fingerprint)
);
CREATE TABLE IF NOT EXISTS passages (
  id TEXT PRIMARY KEY,
  document TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  offset INTEGER NOT NULL,
  length INTEGER NOT NULL,
  excerpt TEXT NOT NULL,
  UNIQUE (document, offset)
);
CREATE VIRTUAL TABLE IF NOT EXISTS passage_search USING fts5(
  title, excerpt, tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS passage_insert AFTER INSERT ON passages BEGIN
  INSERT INTO passage_search (rowid, title, excerpt) VALUES (
    NEW.rowid, (SELECT title FROM documents WHERE id = NEW.document), NEW.excerpt
  );
END;
CREATE TRIGGER IF NOT EXISTS passage_delete AFTER DELETE ON passages BEGIN
  DELETE FROM passage_search WHERE rowid = OLD.rowid;
END;
"""
EVIDENCE = """
SELECT d.id AS document, p.id AS passage, d.title, p.excerpt, d.url, p.offset, p.length
FROM passages p JOIN documents d ON d.id = p.document
"""


def _chunks(text: str):
    """Yield UTF-8 byte ranges and contiguous passages from the stored revision."""
    offset = 0
    start = 0
    while start < len(text):
        end = min(len(text), start + MAX_PASSAGE_CHARS)
        if end < len(text):
            middle = start + MAX_PASSAGE_CHARS // 2
            boundary = max(text.rfind("\n", middle, end), text.rfind(" ", middle, end))
            if boundary >= 0:
                end = boundary + 1
        segment = text[start:end]
        excerpt = segment.strip()
        if excerpt:
            padding = segment[:len(segment) - len(segment.lstrip())]
            yield offset + len(padding.encode()), len(excerpt.encode()), excerpt
        offset += len(segment.encode())
        start = end


def _clean_title(value: str, limit: int) -> str:
    value = value.strip()
    if not value or len(value) > limit or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError(f"Enter a name from 1 to {limit} characters without control characters.")
    return value


def _query_terms(query: str) -> str:
    terms = list(dict.fromkeys(word.lower() for word in WORD.findall(query) if len(word) >= 2))[:24]
    return " OR ".join(f'"{term}"' for term in terms)


class Store:
    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir).resolve()
        self.data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = self.data_dir / "library.sqlite3"
        self.semantic = os.getenv("BRAIN_COGNEE_ENABLED", "") == "1"
        with self._db() as connection:
            connection.executescript(SCHEMA)

    @contextmanager
    def _db(self):
        with closing(sqlite3.connect(self.path, timeout=5)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA busy_timeout = 5000")
            with connection:
                yield connection

    def create_library(self, name: str) -> dict:
        library = {"id": uuid4().hex, "name": _clean_title(name, 120)}
        try:
            with self._db() as connection:
                connection.execute("INSERT INTO libraries(id, name) VALUES (:id, :name)", library)
        except sqlite3.IntegrityError as error:
            raise ValueError("A library already has that name.") from error
        return library

    def library(self, library_id: str) -> dict | None:
        with self._db() as connection:
            row = connection.execute("SELECT id, name FROM libraries WHERE id = ?", (library_id,)).fetchone()
            return dict(row) if row else None

    def libraries(self) -> list[dict]:
        with self._db() as connection:
            return [dict(row) for row in connection.execute("SELECT id, name FROM libraries ORDER BY name")]

    def add_text(self, library_id: str, title: str, text: str, url: str | None = None) -> dict:
        title = _clean_title(title, 200)
        if url is not None:
            url = public_source_url(url)
        if not text.strip() or "\x00" in text or len(text.encode()) > MAX_SOURCE_BYTES:
            raise ValueError(f"Import non-empty UTF-8 text up to {MAX_SOURCE_BYTES} bytes.")
        fingerprint = hashlib.sha256(json.dumps([title, url, text], ensure_ascii=False).encode()).hexdigest()
        document = uuid4().hex
        passages = [(uuid4().hex, document, offset, length, excerpt) for offset, length, excerpt in _chunks(text)]
        with self._db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            state = connection.execute(
                "SELECT generation, indexed_generation FROM libraries WHERE id = ?", (library_id,)
            ).fetchone()
            if not state:
                raise ValueError("Library not found.")
            existing = connection.execute(
                "SELECT id FROM documents WHERE library = ? AND fingerprint = ?", (library_id, fingerprint)
            ).fetchone()
            if existing:
                return {"id": existing["id"], "title": title, "url": url, "created": False,
                        "semantic_status": self._status(state)}
            count, size = connection.execute(
                "SELECT count(DISTINCT d.id), coalesce(sum(p.length), 0) "
                "FROM documents d JOIN passages p ON p.document = d.id WHERE d.library = ?", (library_id,)
            ).fetchone()
            if count >= MAX_DOCUMENTS:
                raise ValueError(f"Each library supports up to {MAX_DOCUMENTS} sources.")
            if size + len(text.encode()) > MAX_LIBRARY_BYTES:
                raise ValueError(f"This library has reached its {MAX_LIBRARY_BYTES}-byte text limit.")
            connection.execute(
                "INSERT INTO documents VALUES (?, ?, ?, ?, ?)", (document, library_id, title, url, fingerprint)
            )
            connection.executemany("INSERT INTO passages VALUES (?, ?, ?, ?, ?)", passages)
            connection.execute("UPDATE libraries SET generation = generation + 1 WHERE id = ?", (library_id,))
        return {"id": document, "title": title, "url": url, "created": True, "passages": len(passages),
                "semantic_status": "pending" if self.semantic else "disabled"}

    def documents(self, library_id: str) -> list[dict]:
        with self._db() as connection:
            rows = connection.execute(
                "SELECT id, title, url FROM documents WHERE library = ? ORDER BY title, id", (library_id,)
            )
            return [dict(row) for row in rows]

    def remove_document(self, library_id: str, document: str) -> bool:
        with self._db() as connection:
            deleted = connection.execute(
                "DELETE FROM documents WHERE library = ? AND id = ?", (library_id, document)
            ).rowcount
            if deleted:
                connection.execute("UPDATE libraries SET generation = generation + 1 WHERE id = ?", (library_id,))
            return bool(deleted)

    def read(self, library_id: str, document: str, passage: str) -> dict | None:
        with self._db() as connection:
            row = connection.execute(
                EVIDENCE + " WHERE d.library = ? AND d.id = ? AND p.id = ?", (library_id, document, passage)
            ).fetchone()
            return dict(row) if row else None

    def search(self, library_id: str, query: str, limit: int = 6) -> list[dict]:
        return self.search_with_status(library_id, query, limit)["results"]

    def search_with_status(self, library_id: str, query: str, limit: int = 6) -> dict:
        query = query.strip()
        if not query or len(query) > MAX_QUERY_CHARS or "\x00" in query:
            raise ValueError(f"Enter a query of at most {MAX_QUERY_CHARS} characters.")
        if type(limit) is not int or not 1 <= limit <= MAX_HITS:
            raise ValueError(f"Search limit must be 1–{MAX_HITS}.")
        with self._db() as connection:
            state = connection.execute(
                "SELECT generation, indexed_generation FROM libraries WHERE id = ?", (library_id,)
            ).fetchone()
        if not state:
            return {"results": [], "retrieval": "lexical", "status": "unavailable"}
        status = self._status(state)
        if status == "ready":
            ranked = self._engine("search", library_id, query=query, limit=limit)
            status = "unavailable"
            if isinstance(ranked, list):
                with self._db() as connection:
                    connection.execute("BEGIN")
                    current = connection.execute(
                        "SELECT generation, indexed_generation FROM libraries WHERE id = ?", (library_id,)
                    ).fetchone()
                    if current and current["generation"] == state["generation"] and self._status(current) == "ready":
                        identifiers = [ident for ident in ranked if isinstance(ident, str) and ID.fullmatch(ident)]
                        rows = []
                        for ident in dict.fromkeys(identifiers):
                            row = connection.execute(
                                EVIDENCE + " WHERE d.library = ? AND p.id = ?", (library_id, ident)
                            ).fetchone()
                            if row:
                                rows.append(dict(row))
                        if rows or not ranked:
                            return {"results": rows[:limit], "retrieval": "cognee", "status": "ready"}
                    elif current:
                        status = "pending"
        terms = _query_terms(query)
        with self._db() as connection:
            rows = connection.execute(
                EVIDENCE + " JOIN passage_search ON passage_search.rowid = p.rowid "
                "WHERE d.library = ? AND passage_search MATCH ? ORDER BY bm25(passage_search, 2, 1), p.id LIMIT ?",
                (library_id, terms, limit),
            ).fetchall() if terms else []
        return {"results": [dict(row) for row in rows], "retrieval": "lexical", "status": status}

    def reindex(self, library_id: str) -> dict:
        if not ID.fullmatch(library_id):
            raise ValueError("Library not found.")
        if not self.semantic:
            return {"status": "disabled"}
        # A separate SQLite lock serializes Cognee dataset replacement across
        # owner processes while the canonical library remains readable.
        with closing(sqlite3.connect(self.data_dir / "index-lock.sqlite3", timeout=1)) as lock:
            try:
                lock.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError as error:
                if error.sqlite_errorcode == sqlite3.SQLITE_BUSY:
                    return {"status": "busy"}
                raise
            with self._db() as connection:
                connection.execute("BEGIN IMMEDIATE")
                state = connection.execute(
                    "SELECT generation FROM libraries WHERE id = ?", (library_id,)
                ).fetchone()
                if not state:
                    raise ValueError("Library not found.")
                connection.execute("UPDATE libraries SET indexed_generation = -1 WHERE id = ?", (library_id,))
            result = self._engine("reindex", library_id)
            if result is not True:
                return {"status": "unavailable"}
            with self._db() as connection:
                indexed = connection.execute(
                    "UPDATE libraries SET indexed_generation = generation WHERE id = ? AND generation = ?",
                    (library_id, state["generation"]),
                ).rowcount
            return {"status": "ready" if indexed else "pending"}

    def _status(self, state: sqlite3.Row) -> str:
        if not self.semantic:
            return "disabled"
        return "ready" if state["generation"] == state["indexed_generation"] else "pending"

    def _engine(self, action: str, library_id: str, **params):
        if not ID.fullmatch(library_id):
            return None
        try:
            result = subprocess.run(
                [sys.executable, "-m", "brain.store"],
                input=json.dumps({"action": action, "library": library_id, "data": str(self.data_dir), **params}),
                encoding="utf-8",
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=900 if action == "reindex" else 30,
                check=True,
            )
            return json.loads(result.stdout)
        except (OSError, ValueError, subprocess.SubprocessError):
            return None


async def _run_engine(request: dict):
    # Bind storage and disable vendor telemetry before the first Cognee import.
    os.environ.update({
        "TELEMETRY_DISABLED": "1",
        "COGNEE_LOG_SEARCH_HISTORY": "false",
        "COGNEE_LOG_FILE": "false",
        "COGNEE_TRACING_ENABLED": "false",
        "LLM_CALL_CAPTURE_ENABLED": "false",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "GLINER_AUTO_INSTALL": "false",
        "EMBEDDING_PROVIDER": "fastembed",
        "EMBEDDING_MODEL": "BAAI/bge-small-en-v1.5",
        "EMBEDDING_DIMENSIONS": "384",
    })
    data = Path(request["data"])
    os.environ["SYSTEM_ROOT_DIRECTORY"] = str(data / "cognee-system")
    os.environ["DATA_ROOT_DIRECTORY"] = str(data / "cognee-data")
    os.environ.setdefault("HF_HOME", str(data / "model-cache"))
    import cognee
    from cognee.modules.engine.operations.setup import setup

    library_id = request["library"]
    if not ID.fullmatch(library_id):
        raise ValueError("Library not found.")
    dataset = "brain_" + library_id
    if request["action"] == "search":
        result = await cognee.recall(
            request["query"], query_type=cognee.SearchType.CHUNKS, datasets=[dataset],
            only_context=True, top_k=request["limit"],
        )
        matches = [MARKER.match(item.text) for item in result if isinstance(getattr(item, "text", None), str)]
        identifiers = list(dict.fromkeys(match[1] for match in matches if match))[:request["limit"]]
        # Some chunks may be split after their leading passage ID. If none
        # can be tied to a stored quote, use the lexical index instead.
        return identifiers if identifiers or not result else None

    store = Store(data)
    with store._db() as connection:
        rows = connection.execute(
            "SELECT p.id, d.title, p.excerpt FROM passages p JOIN documents d ON d.id = p.document "
            "WHERE d.library = ? ORDER BY d.id, p.offset", (library_id,)
        ).fetchall()
    # Cognee 1.6.1 initializes its relational tables in setup. Dataset
    # inspection needs it on a completely fresh volume, before remember().
    await setup()
    for existing in await cognee.datasets.list_datasets():
        if existing.name == dataset:
            await cognee.datasets.empty_dataset(existing.id)
    if rows:
        inputs = [f"BrainPassage:{row['id']}\n{row['title']}\n\n{row['excerpt']}" for row in rows]
        result = await cognee.remember(
            inputs, dataset_name=dataset, self_improvement=False,
        )
        return bool(result)
    return True


def _run_subprocess():
    import asyncio
    from contextlib import redirect_stdout

    request = json.load(sys.stdin)
    with redirect_stdout(sys.stderr):
        result = asyncio.run(_run_engine(request))
    sys.stdout.write(json.dumps(result))


if __name__ == "__main__":
    _run_subprocess()
