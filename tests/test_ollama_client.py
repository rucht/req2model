"""OllamaClient without a running server: the HTTP call is replaced by a fake."""

import io
import json
import urllib.error
import urllib.request
from typing import Any

import pytest

from req2model.llm import MockLLM, OllamaClient, make_llm


class FakeResponse(io.BytesIO):
    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


def test_sends_prompt_model_and_seed(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: dict[str, Any] = {}

    def fake_urlopen(request: urllib.request.Request, timeout: float) -> FakeResponse:
        sent["url"] = request.full_url
        sent["body"] = json.loads(request.data)  # type: ignore[arg-type]
        return FakeResponse(json.dumps({"response": '{"name": "X"}'}).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    answer = OllamaClient(model="tiny", seed=4, host="http://ollama:1").complete("hello")

    assert answer == '{"name": "X"}'
    assert sent["url"] == "http://ollama:1/api/generate"
    assert sent["body"]["model"] == "tiny"
    assert sent["body"]["prompt"] == "hello"
    assert sent["body"]["stream"] is False
    assert sent["body"]["options"]["seed"] == 4


def test_unreachable_server_gives_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(request: urllib.request.Request, timeout: float) -> FakeResponse:
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    with pytest.raises(RuntimeError, match="is 'ollama serve' running"):
        OllamaClient().complete("hello")


def test_make_llm_switch() -> None:
    assert isinstance(make_llm("mock", seed=2), MockLLM)
    client = make_llm("ollama", seed=2, model="tiny")
    assert isinstance(client, OllamaClient)
    assert (client.model, client.seed) == ("tiny", 2)
    with pytest.raises(ValueError):
        make_llm("gpt")
