import json
from unittest.mock import MagicMock

import pytest

from backend import ai_handler as ai
from utils import export


@pytest.fixture
def requests(monkeypatch):
    post = MagicMock()
    response = post.return_value
    response.status_code = 200
    response.__enter__.return_value = response
    response.json.return_value = {
        "choices": [{"message": {"content": "### Explanation\nExample\n### Summary\nSummary"}}]
    }
    response.iter_lines.return_value = [
        b": keepalive",
        b'data: {"choices":[{"delta":{"content":"Hello"}}]}',
        b"data: [DONE]",
    ]
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake")
    monkeypatch.setattr(ai.requests, "post", post)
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
        assert body["model"] == "openrouter/free"
        assert "models" not in body and "plugins" not in body
        assert body["provider"]["max_price"] == dict(prompt=0, completion=0, request=0, image=0)
        assert req.kwargs["allow_redirects"] is False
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
