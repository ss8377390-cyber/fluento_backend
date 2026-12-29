import json
import sqlite3
import threading
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import get_settings

_lock = threading.RLock()
_conn: Optional[sqlite3.Connection] = None


def _serialize_value(val: Any) -> Any:
    if isinstance(val, datetime):
        dt = val if val.tzinfo else val.replace(tzinfo=timezone.utc)
        return {"__dt__": dt.isoformat()}
    if isinstance(val, Enum):
        return val.value
    if isinstance(val, dict):
        return {k: _serialize_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_serialize_value(v) for v in val]
    return val


def _deserialize_value(val: Any) -> Any:
    if isinstance(val, dict):
        if "__dt__" in val and len(val) == 1:
            return datetime.fromisoformat(val["__dt__"])
        return {k: _deserialize_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_deserialize_value(v) for v in val]
    return val


def get_sqlite_connection() -> sqlite3.Connection:
    global _conn
    with _lock:
        if _conn is not None:
            return _conn
        settings = get_settings()
        db_path = Path(settings.database_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(str(db_path), check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS auth_accounts (
                uid TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                display_name TEXT NOT NULL,
                email_verified INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS documents (
                collection TEXT NOT NULL,
                doc_id TEXT NOT NULL,
                data_json TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (collection, doc_id)
            );

            CREATE TABLE IF NOT EXISTS password_resets (
                email TEXT PRIMARY KEY,
                reset_code TEXT NOT NULL,
                expires_at TEXT NOT NULL
            );
            """
        )
        _conn.commit()
        return _conn


class DocumentSnapshot:
    def __init__(self, doc_id: str, data: Optional[Dict[str, Any]]) -> None:
        self.id = doc_id
        self._data = data

    @property
    def exists(self) -> bool:
        return self._data is not None

    def to_dict(self) -> Optional[Dict[str, Any]]:
        return dict(self._data) if self._data is not None else None


class DocumentReference:
    def __init__(self, conn: sqlite3.Connection, collection: str, doc_id: str) -> None:
        self._conn = conn
        self._collection = collection
        self._doc_id = doc_id

    def get(self) -> DocumentSnapshot:
        with _lock:
            row = self._conn.execute(
                "SELECT data_json FROM documents WHERE collection = ? AND doc_id = ?",
                (self._collection, self._doc_id),
            ).fetchone()
            if row is None:
                return DocumentSnapshot(self._doc_id, None)
            parsed = _deserialize_value(json.loads(row["data_json"]))
            return DocumentSnapshot(self._doc_id, parsed)

    def set(self, data: Dict[str, Any], merge: bool = False) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        with _lock:
            payload = dict(data)
            if merge:
                existing = self.get().to_dict() or {}
                payload = {**existing, **payload}
            encoded = json.dumps(_serialize_value(payload), ensure_ascii=False)
            self._conn.execute(
                """
                INSERT INTO documents (collection, doc_id, data_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(collection, doc_id)
                DO UPDATE SET data_json = excluded.data_json, updated_at = excluded.updated_at
                """,
                (self._collection, self._doc_id, encoded, now_iso),
            )
            self._conn.commit()

    def update(self, updates: Dict[str, Any]) -> None:
        self.set(updates, merge=True)

    def delete(self) -> None:
        with _lock:
            self._conn.execute(
                "DELETE FROM documents WHERE collection = ? AND doc_id = ?",
                (self._collection, self._doc_id),
            )
            self._conn.commit()


class CollectionQuery:
    def __init__(
        self,
        conn: sqlite3.Connection,
        collection: str,
        filters: Optional[List[Tuple[str, str, Any]]] = None,
    ) -> None:
        self._conn = conn
        self._collection = collection
        self._filters = filters or []

    def where(self, field: str, op: str, value: Any) -> "CollectionQuery":
        return CollectionQuery(
            self._conn,
            self._collection,
            [*self._filters, (field, op, value)],
        )

    def stream(self) -> List[DocumentSnapshot]:
        with _lock:
            rows = self._conn.execute(
                "SELECT doc_id, data_json FROM documents WHERE collection = ?",
                (self._collection,),
            ).fetchall()
        results: List[DocumentSnapshot] = []
        for row in rows:
            data = _deserialize_value(json.loads(row["data_json"]))
            matched = True
            for field, op, expected in self._filters:
                actual = data.get(field)
                if op == "==" and actual != expected:
                    matched = False
                    break
            if matched:
                results.append(DocumentSnapshot(row["doc_id"], data))
        return results


class CollectionReference(CollectionQuery):
    def document(self, doc_id: str) -> DocumentReference:
        return DocumentReference(self._conn, self._collection, doc_id)


class WriteBatch:
    def __init__(self) -> None:
        self._ops: List[Tuple[DocumentReference, Dict[str, Any], bool]] = []

    def set(
        self, doc_ref: DocumentReference, data: Dict[str, Any], merge: bool = False
    ) -> None:
        self._ops.append((doc_ref, data, merge))

    def commit(self) -> None:
        with _lock:
            for doc_ref, data, merge in self._ops:
                doc_ref.set(data, merge=merge)
            self._ops.clear()


class LocalDatabaseClient:
    """Firestore-compatible local SQLite document store."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def collection(self, name: str) -> CollectionReference:
        return CollectionReference(self._conn, name)

    def batch(self) -> WriteBatch:
        return WriteBatch()


class LocalBlob:
    def __init__(self, root: Path, path: str) -> None:
        self._target = root / path

    def upload_from_string(self, data: bytes, content_type: str = "") -> None:
        self._target.parent.mkdir(parents=True, exist_ok=True)
        self._target.write_bytes(data)


class LocalStorageBucket:
    def __init__(self, root: Path) -> None:
        self._root = root
        self._root.mkdir(parents=True, exist_ok=True)

    def blob(self, path: str) -> LocalBlob:
        return LocalBlob(self._root, path)


def get_db_client() -> LocalDatabaseClient:
    return LocalDatabaseClient(get_sqlite_connection())


def get_storage_bucket() -> LocalStorageBucket:
    settings = get_settings()
    return LocalStorageBucket(Path(settings.storage_dir))


def delete_auth_account(uid: str) -> None:
    conn = get_sqlite_connection()
    with _lock:
        conn.execute("DELETE FROM auth_accounts WHERE uid = ?", (uid,))
        conn.execute("DELETE FROM documents WHERE doc_id = ?", (uid,))
        conn.commit()
