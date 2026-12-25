"""Network-isolated release checks for the streaming Desk and adaptive tutor."""

import json
from unittest.mock import Mock

import pytest

from backend import ai_handler as ai
from frontend.components import _saved_lesson

LESSON = (
    "### Explanation\nA wave.\n### Summary\nEnergy.\n### Important Points\n- Waves\n### Quiz\n"
    + "".join(f"**Q{i} [SHORT]:** Question {i}?\n**Answer:** Yes\n" for i in range(1, 4))
)


def packet(content, reason=None):
    return (
        "data: "
        + json.dumps(
            {
                "choices": [
                    {"delta": {"content": content, "reasoning": "PRIVATE"}, "finish_reason": reason}
                ]
            }
        )
        + "\n\n"
    )


def install(monkeypatch, events):
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake")
    calls = []

    async def send(req):
        body = json.loads(req.content)
        calls.append(body)
        assert not any(body["provider"]["max_price"].values())
        if len(calls) == 1:
            return ai.httpx.Response(
                200, headers={"content-type": "text/event-stream; charset=utf-8"}, text=events
            )
        return ai.httpx.Response(200, json={"choices": [{"message": {"content": LESSON}}]})

    client = ai.httpx.AsyncClient(transport=ai.httpx.MockTransport(send))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda **kw: client)
    return calls


def test_live_preview(monkeypatch):
    calls = install(
        monkeypatch,
        ": keepalive\n\n" + packet("### Explanation\n") + packet(LESSON[16:], "stop") + "data: [DONE]\n",
    )
    drafts = []
    history = []
    result = ai.generate("PRIVATE", "Beginner", "Learn Mode", preview=drafts.append, history=history)
    assert drafts and len(result["quiz"]) == 3 and calls[0]["stream"]
    assert len(calls) == 1 and history[0]["status"] == "Ready"
    assert "PRIVATE" not in str([drafts, result, history])


@pytest.mark.parametrize(
    "end", ["", "data: [DONE]\n", "data: malformed\n", packet("", "length"), packet("", "stop")]
)
def test_broken_stream_never_saved(monkeypatch, end):
    calls = install(monkeypatch, packet("draft") + end)
    history = []
    retry = Mock()
    result = ai.generate(
        "Waves", "Beginner", "Learn Mode", preview=Mock(), history=history, on_retry=retry
    )
    assert len(calls) == 2 and not calls[1]["stream"] and "draft" not in result["raw"]
    retry.assert_called_once()
    assert ai.routes(history) == (ai.MODEL, ai.TEXT_MODEL)
    assert ai.routes(history, True) == (ai.MODEL, ai.MODEL)
    assert ai.routes([])[0] == ai.TEXT_MODEL
    monkeypatch.setattr(ai, "monotonic", lambda: history[-1]["at"] + 301)
    assert ai.routes(history)[0] == ai.TEXT_MODEL


def test_stream_refusal_stops(monkeypatch):
    calls = install(monkeypatch, packet("", "content_filter"))
    with pytest.raises(ai.ModelError):
        ai.generate("Waves", "Intermediate", "Learn Mode", preview=Mock())
    assert len(calls) == 1


def test_reuse_is_scoped_to_current_workspace():
    lesson = dict(title="RAM", subject="CS", mode="Learn Mode", level="Beginner", source="")
    book = {"lessons": [lesson]}
    args = ("RAM", "CS", "Learn Mode", "Beginner")
    assert _saved_lesson(book, *args) is lesson
    for i in range(4):
        other = list(args)
        other[i] = "different"
        assert not _saved_lesson(book, *other)
    lesson["source"] = "Image"
    assert not _saved_lesson(book, *args)
    assert not _saved_lesson({"lessons": []}, *args)


def test_instruction_only(monkeypatch):
    item = {
        "title": "Waves",
        "material": {"explanation": "Test"},
        "turns": [],
        "notes": "PRIVATE",
        "results": {"0": "incorrect"},
        "mistakes": {"0": {"misses": 2, "note": "PRIVATE"}},
    }
    request = Mock()
    request.return_value.__enter__ = Mock(
        return_value=Mock(
            iter_lines=lambda: [b'data: {"choices":[{"delta":{"content":"Example"}}]}', b"data: [DONE]"]
        )
    )
    request.return_value.__exit__ = Mock(return_value=False)
    monkeypatch.setattr(ai, "_request", request)
    list(ai.followup(item, "Why?", coach=True))
    prompt = request.call_args.args[0]
    assert "first principles" in prompt and "PRIVATE" not in prompt and "incorrect" not in prompt
    item["results"] = dict.fromkeys("012", "correct")
    assert "harder" in ai.tutor_hint(item)
    list(ai.followup(item, "Why?"))
    assert "Teaching approach" not in request.call_args.args[0]


def test_plain_quiz_tags_and_bold_sections():
    sample = "**Explanation**\nExample\n**Summary**\nSummary\n**Quiz**\nQ1 [SHORT]: Why?\nAnswer: Heat"
    item = ai.parse_study_material(sample)
    assert item["explanation"] == "Example" and item["quiz"][0]["answer"] == "Heat"
