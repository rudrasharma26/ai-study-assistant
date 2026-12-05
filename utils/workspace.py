"""Backend-independent workspace models and storage contract."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol


@dataclass(frozen=True)
class Subject:
    id: str
    owner_id: str
    name: str
    exam_date: date | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class Conversation:
    id: str
    subject_id: str
    created_at: datetime


@dataclass(frozen=True)
class Message:
    id: str
    conversation_id: str
    position: int
    role: str
    content: str
    created_at: datetime


class WorkspaceStore(Protocol):
    def create_subject(self, owner_id: str, name: str, exam_date: date | None = None) -> Subject: ...
    def list_subjects(self, owner_id: str) -> list[Subject]: ...
    def get_conversation(self, owner_id: str, subject_id: str) -> Conversation: ...
    def append_message(
        self, owner_id: str, conversation_id: str, role: str, content: str, submission_id: str
    ) -> Message:
        """Replay the same submission ID and payload to get the original message."""
        ...

    def get_history(self, owner_id: str, conversation_id: str) -> list[Message]: ...