import hashlib
import re
import secrets
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

ID_PATTERN = r"^[0-9a-f]{32}$"
TOKEN_PATTERN = re.compile(r"brain_[0-9a-f]{64}")
DEFAULT_TTL_SECONDS = 7 * 24 * 60 * 60
MAX_TTL_SECONDS = 365 * 24 * 60 * 60


@dataclass(frozen=True)
class Grant:
    digest: str
    library_id: str


class TokenStore:
    def __init__(self, data_dir: str | Path):
        directory = Path(data_dir)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = directory / "tokens.sqlite3"
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS access_grants (
                    id TEXT PRIMARY KEY NOT NULL,
                    token_digest TEXT UNIQUE NOT NULL,
                    library_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=3)
        connection.row_factory = sqlite3.Row
        return connection

    def issue(self, library_id: str, name: str, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> dict:
        if not re.fullmatch(ID_PATTERN, library_id):
            raise ValueError("Invalid library ID.")
        name = name.strip()
        if not 1 <= len(name) <= 80 or not name.isprintable():
            raise ValueError("Grant name must contain 1–80 printable characters.")
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= MAX_TTL_SECONDS:
            raise ValueError("Grant lifetime must be between one second and one year.")
        grant_id = secrets.token_hex(16)
        token = "brain_" + secrets.token_hex(32)
        now = int(time.time())
        expires_at = now + ttl_seconds
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                INSERT INTO access_grants (id, token_digest, library_id, name, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (grant_id, self._digest(token), library_id, name, now, expires_at),
            )
        return {
            "id": grant_id,
            "library_id": library_id,
            "name": name,
            "created_at": now,
            "expires_at": expires_at,
            "token": token,
        }

    def list(self, library_id: str | None = None) -> list[dict]:
        query = "SELECT id, library_id, name, created_at, expires_at, revoked_at FROM access_grants"
        params = ()
        if library_id is not None:
            if not re.fullmatch(ID_PATTERN, library_id):
                raise ValueError("Invalid library ID.")
            query += " WHERE library_id = ?"
            params = (library_id,)
        with closing(self._connect()) as connection:
            return [
                dict(row)
                for row in connection.execute(query + " ORDER BY created_at DESC, id", params)
            ]

    def revoke(self, token_id: str) -> bool:
        if not re.fullmatch(ID_PATTERN, token_id):
            return False
        with closing(self._connect()) as connection, connection:
            return connection.execute(
                "UPDATE access_grants SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL",
                (int(time.time()), token_id),
            ).rowcount == 1

    @staticmethod
    def _digest(token: str) -> str:
        return hashlib.sha256(token.encode("ascii")).hexdigest()

    def authenticate(self, token: str) -> Grant | None:
        if not TOKEN_PATTERN.fullmatch(token):
            return None
        return self.active_grant(self._digest(token))

    def active_grant(self, digest: str) -> Grant | None:
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT library_id FROM access_grants
                WHERE token_digest = ? AND revoked_at IS NULL AND expires_at > ?
                """,
                (digest, int(time.time())),
            ).fetchone()
        return Grant(digest=digest, library_id=row["library_id"]) if row else None
