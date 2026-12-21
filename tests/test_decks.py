"""No-provider deck creation, portable materials and validation."""

import json

import pytest

from backend import decks, exams, transfer
from backend import learning as L

SAMPLE = "One | uno\nTwo | dos\nThree | tres\nFour | cuatro\nFive | cinco"


def test_paste_and_reverse():
    raw = "  A | B\t either\r\n  \n hola | नमस्ते  \n"
    pairs = decks.parse(raw, reverse=True)
    assert pairs == [("either", "A | B"), ("नमस्ते", "hola")]
    quiz = decks.material(pairs)["quiz"]
    assert quiz[0] == {"type": "short", "question": "either", "answer": "A | B"}


@pytest.mark.parametrize(
    "text",
    [
        "",
        "No separator",
        "A||B",
        "a\tb\tc",
        "a | ",
        " | b",
        "a | A",
        "A b | hi\na   B | hello",
        "a | " + "x" * 701,
        "x" * (decks.MAX_TEXT + 1),
        "\n".join(f"{i}|x" for i in range(31)),
    ],
)
def test_reject_ambiguous_rows_and_limits(text):
    with pytest.raises(ValueError):
        decks.parse(text)


def test_reverse_and_multiple_choice_ambiguity():
    text = "a | yes\nb | no\nc | YES\nd | maybe"
    pairs = decks.parse(text)
    assert len(decks.material(pairs)["quiz"]) == 4
    with pytest.raises(ValueError, match="Lines 1 and 3"):
        decks.parse(text, reverse=True)
    for values in [pairs, pairs[:3]]:
        with pytest.raises(ValueError, match="distinct"):
            decks.material(values, choices=True)


def test_answer_key_roundtrip_and_grading():
    pairs = decks.parse(SAMPLE)
    cards = decks.material(pairs, choices=True)
    assert decks.material(pairs, choices=True) == cards
    for (prompt, answer), q in zip(pairs, cards["quiz"], strict=True):
        assert q["question"] == prompt
        assert len(set(q["options"].values())) == 4
        assert L.answer_text(q) == answer
    book = L.workspace()
    candidate = decks.prepare(book, "Numbers", "Inbox", cards)
    assert book == L.workspace()
    assert not candidate["activity"] and not candidate["history"]
    with pytest.raises(ValueError, match="already"):
        decks.prepare(candidate, "Copy", "Inbox", cards)
    for title, subject in (("", "Inbox"), ("Numbers", "Missing")):
        with pytest.raises(ValueError):
            decks.prepare(book, title, subject, cards)
    pack = transfer.parse(transfer.export_pack(candidate["lessons"]))
    copy = transfer.merge(book, pack, [0])
    exams.start(copy, list(exams.bank(copy)), "Marked cards")
    for q in cards["quiz"]:
        exams.respond(copy, q["answer"], False)
    exams.submit(copy)
    exams.finish(copy, L.today())
    assert copy["exam_history"][0]["correct"] == 5
    backup = transfer.parse(json.dumps(copy).encode())
    assert transfer.merge(book, backup, [0])["lessons"] == copy["lessons"]
