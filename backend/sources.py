"""Bounded local source preparation. Never send a file name or raw PDF to a model."""

import base64
import io
import re
from collections import Counter

from PIL import Image, ImageOps
from pypdf import PdfReader

MAX_FILE = 8 * 1024**2
MAX_PAGES = 40
MAX_CONTEXT = 14000


def read_pages(data, kind):
    if not data or len(data) > MAX_FILE:
        raise ValueError("Choose a nonempty file up to 8 MB.")
    if kind in ("txt", "md"):
        text = data.decode("utf-8-sig", errors="replace").strip()
        if not text or len(text) > 120000:
            raise ValueError("Choose a text file with 1 to 120,000 characters.")
        return [(i // 3000 + 1, text[i : i + 3000]) for i in range(0, len(text), 3000)]
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted or len(reader.pages) > MAX_PAGES:
        raise ValueError("Use an unlocked PDF of up to 40 pages.")
    pages = []
    for i, page in enumerate(reader.pages, 1):
        value = (page.extract_text() or "").replace("\x00", "").strip()
        if value:
            pages.append((i, value[:12000]))
    if not pages:
        raise ValueError("No readable text. Try an image of the page instead.")
    return pages


def image_url(data):
    if not data or len(data) > MAX_FILE:
        raise ValueError("Choose an image up to 8 MB.")
    with Image.open(io.BytesIO(data), formats=("JPEG", "PNG")) as image:
        if image.width * image.height > 16_000_000:
            raise ValueError("Use an image under 16 megapixels.")
        image.thumbnail((1600, 1600))
        output = io.BytesIO()
        rgb = ImageOps.exif_transpose(image).convert("RGB")
        rgb.save(output, format="JPEG", quality=86)
    return "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode()


def select_passages(pages, query, limit=MAX_CONTEXT):
    """Rank overlapping passages using local token counts. Preserve page numbers."""
    words = {w for w in re.findall(r"\w+", query.casefold()) if len(w) >= 3}
    blocks = []
    for page, text in pages:
        for offset in range(0, len(text), 1500):
            excerpt = text[offset : offset + 1650]
            terms = Counter(re.findall(r"\w+", excerpt.casefold()))
            score = sum(3 + min(terms[w], 4) for w in words if terms[w])
            blocks.append((-score, offset, page, excerpt))
    result = []
    for _, _, page, passage in sorted(blocks):
        content = f"[p. {page}] {passage.strip()}"
        if limit < 80:
            break
        result.append((page, content[:limit]))
        limit -= len(result[-1][1]) + 2
    return result


def local_lesson(passages):
    """Create verbatim reading notes and cloze questions without any model."""
    sentences = []
    seen = set()
    for page, passage in passages:
        text = " ".join(passage.split("] ", 1)[-1].split())
        for line in re.split(r"(?<=[.!?])\s+", text):
            if 38 <= len(line) <= 340 and line not in seen:
                seen.add(line)
                sentences.append((page, line))
                break
    if not sentences:
        raise ValueError("Use prose with complete sentences or try AI generation.")
    quiz = []
    for page, line in sentences[:6]:
        candidates = re.findall(r"\b[^\W\d_]{5,}\b", line)
        if candidates:
            word = max(candidates, key=len)
            quiz.append(
                {
                    "type": "short",
                    "question": f"Fill the gap · p. {page}\n\n"
                    + re.sub(r"\b" + re.escape(word) + r"\b", "▢", line, flags=re.IGNORECASE),
                    "answer": word,
                }
            )
    key_lines = [f"- {s} [p. {p}]" for p, s in sentences]
    return {
        "explanation": "\n\n".join(text for _, text in passages),
        "summary": "\n".join(key_lines[:3]),
        "important_points": "\n".join(key_lines),
        "quiz": quiz,
    }
