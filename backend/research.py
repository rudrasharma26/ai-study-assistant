"""Bounded extractive summaries and cross-document retrieval. No model calls."""

import re
from collections import Counter
from dataclasses import dataclass

from backend import sources

MAX_DOCS = 4
STOP = set(
    """a an the and for from with that this by into what which who how why where when
does did can are was were is has have had its their about explain describe give some
compare between these those both they also than tell could would should will your
each other our you more most all there such show list please using used through
of to at in on as if it do or be we me my""".split()
)


@dataclass(frozen=True)
class Finding:
    doc: int
    unit: str
    page: int
    text: str
    context: str

    @property
    def cite(self):
        return f"D{self.doc} · {self.unit} {self.page}"


def read(files):
    if not 1 <= len(files) <= MAX_DOCS or sum(len(data) for _, data in files) > sources.MAX_FILE:
        raise ValueError("Choose one to four documents totaling up to 8 MB.")
    docs = []
    for number, (kind, data) in enumerate(files, 1):
        try:
            if kind not in ("pdf", "txt", "md"):
                raise ValueError()
            pages = sources.read_pages(data, kind)
        except Exception:
            raise ValueError(
                f"D{number} could not be read. Use UTF-8 text or an unlocked PDF with selectable text, up to 40 pages."
            ) from None
        docs.append(("page" if kind == "pdf" else "block", pages))
    return docs


def _terms(text):
    return {w for w in re.findall(r"\w+", text.casefold()) if w not in STOP and len(w) > 1}


def _sentences(doc, unit, pages):
    seen = set()
    for page, raw in pages:
        text = " ".join(raw.replace("\x00", " ").split())
        for match in re.finditer(r".+?(?:[.!?。！？](?=\s|$)|$)", text):
            line = match.group().strip()
            if not 18 <= len(line) <= 500 or line.casefold() in seen:
                continue
            terms = _terms(line)
            if not terms:
                continue
            seen.add(line.casefold())
            start, end = max(0, match.start() - 180), min(len(text), match.end() + 180)
            context = ("… " if start else "") + text[start:end] + (" …" if end < len(text) else "")
            yield Finding(doc, unit, page, line, context), terms


def common_terms(docs):
    """Surface repeated words shared by separate documents for quick comparisons."""
    frequency = Counter()
    coverage = Counter()
    for _, pages in docs:
        terms = Counter(
            t
            for _, text in pages
            for t in re.findall(r"\b[^\W\d_]{4,}\b", text.casefold())
            if t not in STOP
        )
        frequency.update(terms)
        coverage.update(terms.keys())
    shared = [t for t in coverage if coverage[t] > 1]
    return sorted(shared, key=lambda t: (-coverage[t], -frequency[t], t))[:5]


def find(docs, query=""):
    """Balance documents. Rank by question coverage or recurring terms in each source."""
    wanted = _terms(query)
    if query.strip() and not wanted:
        return []
    results = []
    for n, (unit, pages) in enumerate(docs, 1):
        rows = list(_sentences(n, unit, pages))
        counts = Counter(term for _, terms in rows for term in terms)
        ranked = []
        for row, terms in rows:
            shared = wanted & terms
            if wanted and len(shared) < min(2, len(wanted)):
                continue
            centrality = sum(min(counts[t] - 1, 6) for t in terms) / len(terms) ** 0.5
            ranked.append(((len(shared), centrality), row, terms))
        chosen = []
        for _, row, terms in sorted(ranked, key=lambda r: r[0], reverse=True):
            if any(len(terms & old) / len(terms | old) > 0.8 for old in chosen):
                continue
            chosen.append(terms)
            results.append(row)
            if len(chosen) == (2 if wanted else 3):
                break
    return results


def digest(rows):
    return "\n\n".join(f"[{r.cite}] {r.text}" for r in rows)


def material(rows):
    """Keep document labels in the lesson and exercises, never original filenames."""
    groups = {}
    quiz = []
    for row in rows:
        groups.setdefault(row.doc, []).append(row)
        words = [w for w in re.findall(r"\b[^\W\d_]{4,40}\b", row.text) if w.casefold() not in STOP]
        if words:
            word = max(words, key=len)
            gap = re.sub(r"\b" + re.escape(word) + r"\b", "▢", row.text, flags=re.I)
            quiz.append(
                {"type": "short", "question": f"Fill the gap · {row.cite}\n\n{gap}", "answer": word}
            )
    return {
        "explanation": "\n\n".join(
            f"#### Document {n}\n\n{digest(items)}" for n, items in groups.items()
        ),
        "summary": digest([items[0] for items in groups.values()]),
        "important_points": digest(rows),
        "quiz": quiz,
    }
