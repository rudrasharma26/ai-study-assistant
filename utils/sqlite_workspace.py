"""SQLite implementation of WorkspaceStore for local development."""

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4

from utils.workspace import Conversation, Message, Subject


_SCHEMA = """
CREATE TABLE IF NOT EXISTS subjects (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    name TEXT NOT NULL,
    exam_date TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS subjects_by_owner ON subjects (owner_id, created_at, id);

CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL UNIQUE REFERENCES subjects (id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    position INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,
    conversation_id TEXT NOT NULL REFERENCES conversations (id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    submission_id TEXT NOT NULL,
    UNIQUE (conversation_id, submission_id)
);
CREATE INDEX IF NOT EXISTS messages_in_order ON messages (conversation_id, position);
"""


def _required_text(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be non-empty text")
    return value


def _subject(row: sqlite3.Row) -> Subject:
    return Subject(
        row["id"], row["owner_id"], row["name"],
        date.fromisoformat(row["exam_date"]) if row["exam_date"] else None,
        datetime.fromisoformat(row["created_at"]), datetime.fromisoformat(row["updated_at"]),
    )


def _message(row: sqlite3.Row) -> Message:
    return Message(
        row["id"], row["conversation_id"], row["position"], row["role"],
        row["content"], datetime.fromisoformat(row["created_at"]),
    )


class SQLiteWorkspaceStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.executescript(_SCHEMA)

    @contextmanager
    def _connection(self):
        connection = sqlite3.connect(self.path)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                yield connection
        finally:
            connection.close()

    def create_subject(self, owner_id: str, name: str, exam_date: date | None = None) -> Subject:
        _required_text(owner_id, "owner_id")
        name = _required_text(name, "name").strip()
        if exam_date is not None and type(exam_date) is not date:
            raise ValueError("exam_date must be a date")
        subject_id = str(uuid4())
        now = datetime.now(timezone.utc)
        with self._connection() as connection:
            connection.execute(
                """INSERT INTO subjects (id, owner_id, name, exam_date, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (subject_id, owner_id, name, exam_date.isoformat() if exam_date else None,
                 now.isoformat(), now.isoformat()),
            )
            connection.execute(
                "INSERT INTO conversations (id, subject_id, created_at) VALUES (?, ?, ?)",
                (str(uuid4()), subject_id, now.isoformat()),
            )
        return Subject(subject_id, owner_id, name, exam_date, now, now)

    def list_subjects(self, owner_id: str) -> list[Subject]:
        _required_text(owner_id, "owner_id")
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM subjects WHERE owner_id = ? ORDER BY created_at, id", (owner_id,),
            )
            return [_subject(row) for row in rows]

    def get_conversation(self, owner_id: str, subject_id: str) -> Conversation:
        _required_text(owner_id, "owner_id")
        _required_text(subject_id, "subject_id")
        with self._connection() as connection:
            row = connection.execute(
                """SELECT c.* FROM conversations AS c JOIN subjects AS s ON s.id = c.subject_id
                   WHERE s.owner_id = ? AND s.id = ?""",
                (owner_id, subject_id),
            ).fetchone()
        if row is None:
            raise LookupError("Subject not found")
        return Conversation(row["id"], row["subject_id"], datetime.fromisoformat(row["created_at"]))

    @staticmethod
    def _require_conversation(connection, owner_id: str, conversation_id: str) -> None:
        _required_text(owner_id, "owner_id")
        _required_text(conversation_id, "conversation_id")
        row = connection.execute(
            """SELECT c.id FROM conversations AS c JOIN subjects AS s ON s.id = c.subject_id
               WHERE s.owner_id = ? AND c.id = ?""",
            (owner_id, conversation_id),
        ).fetchone()
        if row is None:
            raise LookupError("Conversation not found")

    def append_message(
        self, owner_id: str, conversation_id: str, role: str, content: str, submission_id: str
    ) -> Message:
        if role not in ("user", "assistant", "system"):
            raise ValueError("Invalid message role")
        _required_text(content, "content")
        _required_text(submission_id, "submission_id")
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._require_conversation(connection, owner_id, conversation_id)
            connection.execute(
                """INSERT INTO messages (id, conversation_id, role, content, created_at, submission_id)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT (conversation_id, submission_id) DO NOTHING""",
                (str(uuid4()), conversation_id, role, content,
                 datetime.now(timezone.utc).isoformat(), submission_id),
            )
            row = connection.execute(
                "SELECT * FROM messages WHERE conversation_id = ? AND submission_id = ?",
                (conversation_id, submission_id),
            ).fetchone()
            if (row["role"], row["content"]) != (role, content):
                raise ValueError("Submission ID already used with a different message")
            return _message(row)

    def get_history(self, owner_id: str, conversation_id: str) -> list[Message]:
        with self._connection() as connection:
            connection.execute("BEGIN")
            self._require_conversation(connection, owner_id, conversation_id)
            rows = connection.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY position",
                (conversation_id,),
            )
            return [_message(row) for row in rows]