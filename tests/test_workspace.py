from datetime import date

import pytest

from utils.sqlite_workspace import SQLiteWorkspaceStore


@pytest.fixture
def store(tmp_path):
    return SQLiteWorkspaceStore(tmp_path / "workspace.sqlite3")


def test_create_subject(store):
    subject = store.create_subject("alice", "  Biology  ", date(2027, 1, 2))
    assert subject.name == "Biology"
    assert subject.exam_date == date(2027, 1, 2)
    assert subject.created_at == subject.updated_at
    assert subject.created_at.utcoffset().total_seconds() == 0
    assert store.list_subjects("alice") == [subject]


def test_creates_one_conversation(store):
    subject = store.create_subject("alice", "Math")
    conversation = store.get_conversation("alice", subject.id)
    assert conversation.subject_id == subject.id
    assert store.get_conversation("alice", subject.id) == conversation


def test_message_order_and_reconnect(store):
    subject = store.create_subject("alice", "Math")
    conversation = store.get_conversation("alice", subject.id)
    first = store.append_message("alice", conversation.id, "user", "Hi", "first")
    second = store.append_message("alice", conversation.id, "assistant", "Hello", "second")
    reopened = SQLiteWorkspaceStore(store.path)
    assert reopened.list_subjects("alice") == [subject]
    assert reopened.get_conversation("alice", subject.id) == conversation
    assert reopened.get_history("alice", conversation.id) == [first, second]
    assert first.position < second.position


def test_owner_isolation(store):
    subject = store.create_subject("alice", "Math")
    conversation = store.get_conversation("alice", subject.id)
    assert store.list_subjects("bob") == []
    with pytest.raises(LookupError):
        store.get_conversation("bob", subject.id)
    with pytest.raises(LookupError):
        store.get_history("bob", conversation.id)
    with pytest.raises(LookupError):
        store.append_message("bob", conversation.id, "user", "Hi", "first")


def test_duplicate_submission(store):
    subject = store.create_subject("alice", "Math")
    conversation_id = store.get_conversation("alice", subject.id).id
    message = store.append_message("alice", conversation_id, "user", "Hi", "first")
    reopened = SQLiteWorkspaceStore(store.path)
    assert reopened.append_message("alice", conversation_id, "user", "Hi", "first") == message
    with pytest.raises(ValueError):
        reopened.append_message("alice", conversation_id, "user", "Changed", "first")
    second = reopened.append_message("alice", conversation_id, "user", "Hi", "second")
    assert reopened.get_history("alice", conversation_id) == [message, second]


@pytest.mark.parametrize("owner,name,exam_date", [("", "Math", None), ("alice", " ", None),
                                                 ("alice", "Math", "2027-01-02")])
def test_invalid_subject(store, owner, name, exam_date):
    with pytest.raises(ValueError):
        store.create_subject(owner, name, exam_date)


@pytest.mark.parametrize("role,content,key", [("other", "Hi", "key"), ("user", " ", "key"),
                                               ("user", "Hi", "")])
def test_invalid_message(store, role, content, key):
    subject = store.create_subject("alice", "Math")
    conversation = store.get_conversation("alice", subject.id)
    with pytest.raises(ValueError):
        store.append_message("alice", conversation.id, role, content, key)
    assert store.get_history("alice", conversation.id) == []