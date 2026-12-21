"""Exercise real export shapes, import validation and non-destructive merge."""

import json
from copy import deepcopy
from datetime import date
from pathlib import Path

import pytest

from backend import examples, exams, notebook, transfer
from backend import learning as L

DAY = date(2026, 1, 1)


@pytest.fixture
def book():
    book = L.workspace()
    L.set_subject(book, "Algorithms", DAY)
    item = L.add_lesson(
        book,
        "Search",
        "Algorithms",
        "Learn Mode",
        "Beginner",
        examples.material("Binary search"),
        day=DAY,
    )
    item.update(
        notes="PRIVATE notes",
        turns=[["PRIVATE turn", "answer"]],
        passages=[[1, "PRIVATE passage"]],
        read=[0],
        bookmark=1,
        starred=True,
    )
    L.record_answer(book, item, 0, "partial", DAY, confidence="Sure")
    notebook.annotate(notebook.entries(book)[0], "Concept gap", "PRIVATE correction")
    return book


def test_private_restore_preserves_lesson_without_changing_account(book):
    active = L.workspace()
    active["subjects"]["ALGORITHMS"] = "2030-05-06"
    other = L.add_lesson(
        active, "Other", "Inbox", "Learn Mode", "Beginner", examples.material("Opportunity cost")
    )
    exams.start(active, [(other["id"], 0)], "Daily mix")
    expected = deepcopy(active)
    backup = transfer.parse(json.dumps(book).encode())
    restored = transfer.merge(active, backup, [0])
    assert active == expected
    assert restored["lessons"][0] == dict(book["lessons"][0], subject="ALGORITHMS")
    assert restored["subjects"] == expected["subjects"]
    assert restored["paper"] == expected["paper"] and restored["activity"] == {}
    assert transfer.available(restored, backup) == []
    with pytest.raises(transfer.TransferError):
        transfer.merge(restored, backup, [0])


def test_public_pack_is_allowlisted_and_starts_fresh(book):
    item = book["lessons"][0]
    data = transfer.export_pack([item])
    assert b"PRIVATE" not in data and item["id"].encode() not in data
    assert b'"confidence"' not in data
    assert set(json.loads(data)["lessons"][0]) == {"title", "mode", "level", "subject", "material"}
    pack = transfer.parse(data)
    target = transfer.merge(L.workspace(), pack, [0])
    copy = target["lessons"][0]
    assert copy["material"] == item["material"] and copy["id"] != item["id"]
    assert not any(copy[k] for k in ("turns", "starred", "notes", "results", "cards"))
    assert target["subjects"]["Algorithms"] == "" and target["history"] == []
    assert not transfer.available(book, pack)
    assert not transfer.available(target, pack)


def test_sample_pack_roundtrip_and_limits():
    data = (Path(__file__).resolve().parents[1] / "assets" / "probability.json").read_bytes()
    pack = transfer.parse(data)
    full = transfer.merge(L.workspace(), pack, [0, 1, 2])
    assert len(exams.bank(full)) == 9
    assert transfer.parse(transfer.export_pack(full["lessons"])) == pack
    active = L.workspace()
    for n in range(19):
        L.set_subject(active, str(n))
    with pytest.raises(transfer.TransferError, match="subjects"):
        transfer.merge(active, pack, [0])
    assert "Probability" not in active["subjects"]
    active = L.workspace()
    active["lessons"] = [
        L.fresh_lesson("Search", "Inbox", "Learn Mode", "Beginner", examples.material("Binary search"))
        for _ in range(39)
    ]
    with pytest.raises(transfer.TransferError, match="40 lessons"):
        transfer.merge(active, pack, [0, 1])
    for invalid in ([], [-1], [4], [0, 0]):
        with pytest.raises(transfer.TransferError):
            transfer.merge(active, pack, invalid)


@pytest.mark.parametrize(
    "bad",
    [
        b"",
        b"\xff",
        b"{}",
        b"[]",
        b'{"version":1,"version":1}',
        b'{"version":2}',
        b'{"version":true}',
        b"[" * 1800 + b"]" * 1800,
    ],
)
def test_bad_file(bad):
    with pytest.raises(transfer.TransferError):
        transfer.parse(bad)


@pytest.mark.parametrize(
    "field,value",
    [
        ("id", "bad"),
        ("turns", ["broken"]),
        ("created", "2026-02-31"),
        ("cards", {"0": {"level": 999}}),
        ("results", {"999": "partial"}),
        ("results", {"0": "wrong"}),
        ("confidence", {"1": "Sure"}),
        ("confidence", {"0": "unknown"}),
        ("bookmark", -1),
        ("mistakes", {"0": {"misses": 1, "reason": "unknown"}}),
        ("notes", "PRIVATE" * 1500),
    ],
)
def test_bad_legacy_lesson_is_rejected_without_echoing_values(book, field, value):
    book["lessons"][0][field] = value
    with pytest.raises(transfer.TransferError) as e:
        transfer.parse(json.dumps(book).encode())
    assert "PRIVATE" not in str(e.value)


def test_pack_rejects_hidden_fields_and_invalid_quiz(book):
    raw = json.loads(transfer.export_pack(book["lessons"]))
    lesson = raw["lessons"][0]
    lesson["notes"] = "PRIVATE"
    with pytest.raises(transfer.TransferError):
        transfer.parse(json.dumps(raw).encode())
    del lesson["notes"]
    lesson["material"]["quiz"][0]["answer"] = "X"
    with pytest.raises(transfer.TransferError):
        transfer.parse(json.dumps(raw).encode())
