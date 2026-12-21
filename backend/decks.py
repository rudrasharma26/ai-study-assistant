"""Build ordinary StudyVerse lessons from pasted two-column flashcards."""

from random import Random
from unicodedata import normalize

from backend import learning as L

MODE = "Flashcards"
LIMIT = 30
SIDE_LIMIT = 700
MAX_TEXT = LIMIT * (2 * SIDE_LIMIT + 5)


def _key(value):
    return " ".join(normalize("NFKC", value).casefold().split())


def parse(text, *, reverse=False):
    """A tab takes precedence over a pipe, so spreadsheet cells can contain pipes."""
    pairs, seen = [], {}
    if len(text) > MAX_TEXT:
        raise ValueError("Paste a smaller deck.")
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        fields = line.split("\t" if "\t" in line else "|")
        if len(fields) != 2 or not all(field.strip() for field in fields):
            raise ValueError(f"Line {n} needs two cells. Use a tab or one | between the two sides.")
        front, back = (field.strip() for field in fields)
        if reverse:
            front, back = back, front
        if max(len(front), len(back)) > SIDE_LIMIT:
            raise ValueError(f"Line {n} exceeds {SIDE_LIMIT} characters on one side.")
        key = _key(front)
        if key == _key(back):
            raise ValueError(f"Line {n} has the same text on both sides.")
        if key in seen:
            raise ValueError(f"Lines {seen[key]} and {n} have the same prompt. Make them distinct.")
        seen[key] = n
        pairs.append((front, back))
        if len(pairs) > LIMIT:
            raise ValueError(f"Use at most {LIMIT} cards per deck. Split this list into smaller decks.")
    if not pairs:
        raise ValueError("Add a prompt and answer to start a deck.")
    return pairs


def material(pairs, *, choices=False):
    """Generate a stable answer key, including across Streamlit reruns and sharing."""
    answers = [answer for _, answer in pairs]
    if choices and (len(pairs) < 4 or len({_key(x) for x in answers}) != len(pairs)):
        raise ValueError(
            "Multiple choice needs at least four cards and distinct answers. Try Written instead."
        )
    rng = Random(repr(pairs))
    quiz = []
    for front, answer in pairs:
        question = {"type": "short", "question": front, "answer": answer}
        if choices:
            options = rng.sample([other for other in answers if other != answer], 3) + [answer]
            rng.shuffle(options)
            question.update(
                type="mcq",
                answer="ABCD"[options.index(answer)],
                options=dict(zip("ABCD", options, strict=True)),
            )
        quiz.append(question)
    return {
        "explanation": "\n\n".join(f"**{front}**  \n{back}" for front, back in pairs),
        "summary": "\n".join(f"- {front}" for front, _ in pairs),
        "important_points": "\n".join(f"- {back}" for _, back in pairs),
        "quiz": quiz,
    }


def prepare(book, title, subject, cards):
    """Build a separate workspace so failed saves can leave the original untouched."""
    if len(book["lessons"]) >= L.MAX_LESSONS:
        raise ValueError("Library full. Make room for a new lesson before saving.")
    if not title.strip() or len(title) > 160 or subject not in book["subjects"]:
        raise ValueError("Choose a subject and a deck name of up to 160 characters.")
    if any(item["material"] == cards for item in book["lessons"]):
        raise ValueError("These cards are already in your library.")
    item = L.fresh_lesson(title, subject, MODE, "Custom", cards, "Deck builder")
    return {**book, "lessons": [item, *book["lessons"]]}
