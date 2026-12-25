import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend import ai_handler as ai
from utils import export

QUIZ = "\n### Quiz\n" + "".join(
    f"**Q{i} [SHORT]:** Prompt {i}?\n**Answer:** Answer {i}\n" for i in range(1, 4)
)


@pytest.fixture
def requests(monkeypatch):
    post = MagicMock()
    response = post.return_value
    response.status_code = 200
    response.__enter__.return_value = response
    response.json.return_value = {
        "choices": [{"message": {"content": "### Explanation\nExample\n### Summary\nSummary" + QUIZ}}]
    }
    response.iter_lines.return_value = [
        b": keepalive",
        b'data: {"choices":[{"delta":{"content":"Hello"}}]}',
        b"data: [DONE]",
    ]
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake")
    monkeypatch.setattr(ai.requests, "post", post)
    monkeypatch.setattr(ai.httpx.AsyncClient, "post", AsyncMock(side_effect=post))
    return post


def test_free_only_all_flows(requests):
    ai.generate("Test", "Beginner", "Learn Mode", [(7, "[p. 7] Source text")])
    ai.generate("Picture", "Beginner", "Learn Mode", image="data:image/jpeg;base64,AA==")
    ai.compare("A", "B", "Beginner")
    ai.suggest("Test")
    ai.grade({"question": "Q", "type": "short", "answer": "A"}, "B", True)
    lesson = {
        "title": "Test",
        "material": {"explanation": "A"},
        "notes": "PRIVATE",
        "mistakes": {"0": {"note": "PRIVATE CORRECTION", "misses": 1}},
        "turns": [["Before", "Context"]],
    }
    assert list(ai.followup(lesson, "Question")) == ["Hello"]
    assert requests.call_count == 6
    for req in requests.call_args_list:
        assert req.args == ("https://openrouter.ai/api/v1/chat/completions",)
        body = req.kwargs["json"]
        assert "input_audio" not in str(body)
        assert body["model"] in {"openrouter/free", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free"}
        assert "models" not in body and "plugins" not in body
        assert body["provider"]["max_price"] == dict(prompt=0, completion=0, request=0, image=0)
        assert req.kwargs.get("allow_redirects", req.kwargs.get("follow_redirects")) is False
    assert "[p. 7]" in str(requests.call_args_list[0])
    assert "image_url" in str(requests.call_args_list[1])
    assert "Context" in str(requests.call_args) and "PRIVATE" not in str(requests.call_args)


@pytest.mark.parametrize("status", [302, 401, 402, 429, 503])
def test_no_paid_retry(requests, status):
    requests.return_value.status_code = status
    with pytest.raises(ai.ModelError):
        ai.complete("Test")
    assert requests.call_count == 1


def test_bad_answers(requests):
    requests.return_value.json.return_value = {"choices": []}
    with pytest.raises(ai.ModelError):
        ai.complete("Test")
    requests.return_value.iter_lines.return_value = [b'data: {"error":{}}']
    with pytest.raises(ai.ModelError):
        list(ai.followup({"title": "A", "material": {"explanation": ""}, "turns": []}, "q"))


def test_quiz_no_calls_by_default(requests):
    item = {"type": "short", "question": "Give one", "answer": "Solar cell"}
    ai.grade(item, "sunlight")
    ai.grade({"type": "mcq", "answer": "D"}, "C", True)
    requests.assert_not_called()
    requests.return_value.json.return_value = {
        "choices": [
            {"message": {"content": json.dumps({"verdict": "partial", "feedback": "Try more detail."})}}
        ]
    }
    assert ai.grade(item, "light", True)[0] == "partial"


def test_unicode_comparison():
    data = {"topic_a": "α — β", "topic_b": "sample", "overview": "Quotes ‘hi’"}
    assert export.compare_to_pdf(data).startswith(b"%PDF")
    assert "α — β" in export.compare_to_txt(data).decode()


@pytest.mark.parametrize(
    "bad",
    [
        {"choices": []},
        {"choices": [{"message": {"content": "### Explanation\nTopic\n### Summary\nMissing quiz"}}]},
        {"choices": [{"message": {"content": None, "reasoning": "not an answer"}}]},
        {
            "choices": [
                {"message": {"content": "### Explanation\nA partial answer"}, "finish_reason": "length"}
            ]
        },
        {"choices": [{"message": {"content": "### Explanation"}}]},
    ],
)
def test_lesson_recovery(requests, bad):
    requests.return_value.json.side_effect = [
        bad,
        {
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "content": [
                            {"type": "reasoning", "text": "hidden"},
                            {"type": "text", "text": "### Explanation\nA complete definition.\n"},
                            {"type": "text", "text": "### Summary\nA short summary." + QUIZ},
                        ]
                    },
                }
            ]
        },
    ]
    result = ai.generate("Define Black Holes.", "Intermediate", "Learn Mode", [(1, "[p. 1] excerpt")])
    assert result["explanation"] == "A complete definition." and "hidden" not in result["raw"]
    assert requests.call_count == 2
    for call in requests.call_args_list:
        payload = call.kwargs["json"]
        assert payload["model"] in {ai.TEXT_MODEL, "openrouter/free"} and not any(
            payload["provider"]["max_price"].values()
        )
        assert "[p. 1] excerpt" in str(payload) and "Define Black Holes." in str(payload)
    assert [c.kwargs["json"]["model"] for c in requests.call_args_list] == [ai.TEXT_MODEL, ai.MODEL]
    assert payload["reasoning"]["enabled"] is False


def test_lesson_retry_limit_and_image_preserved(requests):
    requests.return_value.json.return_value = {
        "choices": [{"finish_reason": "length", "message": {"content": "partial"}}]
    }
    with pytest.raises(ai.IncompleteResponse, match="two attempts"):
        ai.generate("Image", "Beginner", "Learn Mode", image="data:image/jpeg;base64,AA==")
    assert requests.call_count == 2
    assert all("image_url" in str(c) for c in requests.call_args_list)


@pytest.mark.parametrize(
    "status,body",
    [
        (429, {}),
        (401, {}),
        (402, {}),
        (200, {"error": {"message": "private"}}),
        (200, {"choices": [{"finish_reason": "content_filter", "message": {"content": "private"}}]}),
        (200, {"choices": [{"message": {"refusal": "private"}}]}),
    ],
)
def test_lesson_provider_failures_not_retried(requests, status, body):
    requests.return_value.status_code = status
    requests.return_value.json.return_value = body
    with pytest.raises(ai.ModelError) as exc:
        ai.generate("Example", "Advanced", "Exam Mode")
    assert requests.call_count == 1 and "private" not in str(exc.value)


@pytest.mark.parametrize("retry", [False, True])
def test_lesson_timeout_cancels_slow_work(monkeypatch, retry):
    import asyncio
    from time import monotonic

    monkeypatch.setenv("OPENROUTER_API_KEY", "fake")
    monkeypatch.setattr(ai, "LESSON_TIMEOUT", 0.18)
    cancelled = []
    attempts = []
    retries = []

    async def stalled(*args, **kwargs):
        attempts.append(monotonic())
        if retry and len(attempts) == 1:
            return ai.httpx.Response(200, json={"choices": []})
        try:
            # Simulate a connection that stays open even while tokens are arriving.
            while True:
                await asyncio.sleep(0.01)
        finally:
            cancelled.append(True)

    client = ai.httpx.AsyncClient(transport=ai.httpx.MockTransport(stalled))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda **kwargs: client)
    start = monotonic()
    with pytest.raises(ai.ModelError, match="timed out"):
        ai.generate(
            "Define Total Internal Reflection.",
            "Intermediate",
            "Learn Mode",
            on_retry=lambda: retries.append(True),
        )
    assert monotonic() - start < 2
    assert len(attempts) == 1 + int(retry) and len(retries) == int(retry)
    assert cancelled == [True]


def test_lesson_network_drop_safe(requests, monkeypatch):
    failed = AsyncMock(side_effect=ai.httpx.ReadError("private data"))
    monkeypatch.setattr(ai.httpx.AsyncClient, "post", failed)
    with pytest.raises(ai.ModelError, match="interrupted"):
        ai.generate("Example", "Beginner", "Learn Mode")
    assert failed.await_count == 2


@pytest.mark.parametrize("status", [404, 408, 429, 500, 502, 503, 504])
def test_temporary_failure_uses_pool(requests, status):
    first = ai.httpx.Response(status, json={"error": {"metadata": {"provider_name": "busy"}}})
    requests.side_effect = [first, requests.return_value]
    assert ai.generate("Waves", "Beginner", "Learn Mode")["explanation"] == "Example"
    assert [c.kwargs["json"]["model"] for c in requests.call_args_list] == [ai.TEXT_MODEL, ai.MODEL]


def test_stalled_primary_switches_and_finishes(monkeypatch):
    import asyncio

    monkeypatch.setenv("OPENROUTER_API_KEY", "fake")
    monkeypatch.setattr(ai, "FIRST_TIMEOUT", 0.05)
    seen = []

    async def send(request):
        body = json.loads(request.content)
        assert not any(body["provider"]["max_price"].values())
        seen.append(body["model"])
        if len(seen) == 1:
            await asyncio.sleep(1)
            pytest.fail("Primary request was not cancelled")
        return ai.httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": "### Explanation\nLight bends.\n### Summary\nRefraction" + QUIZ
                        }
                    }
                ]
            },
        )

    client = ai.httpx.AsyncClient(transport=ai.httpx.MockTransport(send))
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda **kwargs: client)
    assert ai.generate("Optics", "Beginner", "Learn Mode")["explanation"] == "Light bends."
    assert seen == [ai.TEXT_MODEL, ai.MODEL]


@pytest.mark.parametrize(
    "status,error",
    [
        (400, {"message": "retired is not a valid model ID"}),
        (200, {"code": 502, "message": "upstream error"}),
    ],
)
def test_free_route_recovery(requests, status, error):
    requests.side_effect = [ai.httpx.Response(status, json={"error": error}), requests.return_value]
    assert ai.generate("Caves", "Intermediate", "Learn Mode")["explanation"] == "Example"
    assert requests.call_count == 2
    assert requests.call_args.kwargs["json"]["model"] == "openrouter/free"
