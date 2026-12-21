"""Tests for the Gemini and Ollama providers (M2.2, D-034). httpx's fake transport plays
the server, so nothing reaches the network."""

import json
from collections.abc import Callable

import httpx
import pytest

from app.llm import deadline
from app.llm.errors import ProviderConfigError, ProviderUnavailableError
from app.llm.providers.gemini import GeminiProvider
from app.llm.providers.ollama import OllamaProvider
from app.llm.types import ChatMessage

ASK = [ChatMessage(role="user", content="hi")]
KEY = "test-key-not-real"

Handler = Callable[[httpx.Request], httpx.Response]


def gemini_ok(text: str = '{"ok": true}') -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"role": "assistant", "content": text}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 7, "total_tokens": 19},
        },
    )


class Server:
    """Answers requests with the given responses (or errors) in order."""

    def __init__(self, *steps: httpx.Response | Exception) -> None:
        self.steps = list(steps)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def gemini(server: Server, retries: int = 1, sleeps: list[float] | None = None) -> GeminiProvider:
    waits = sleeps if sleeps is not None else []
    return GeminiProvider(
        httpx.Client(transport=httpx.MockTransport(server)),
        model="gemini-x",
        api_key=KEY,
        timeout_seconds=30,
        retries=retries,
        max_output_tokens=500,
        sleep=waits.append,
    )


def ollama(server: Server, retries: int = 0) -> OllamaProvider:
    return OllamaProvider(
        httpx.Client(transport=httpx.MockTransport(server)),
        model="qwen2.5:7b",
        url="http://ollama.test",
        timeout_seconds=30,
        retries=retries,
        max_output_tokens=500,
        sleep=lambda s: None,
    )


def test_gemini_sends_json_mode_with_the_key_and_reads_tokens() -> None:
    server = Server(gemini_ok())

    reply = gemini(server).complete(ASK)

    request = server.requests[0]
    body = json.loads(request.content)
    assert request.headers["Authorization"] == f"Bearer {KEY}"
    assert body["model"] == "gemini-x"
    assert body["messages"] == [{"role": "user", "content": "hi"}]
    assert body["response_format"] == {"type": "json_object"}
    assert body["temperature"] == 0 and body["max_tokens"] == 500
    assert (reply.provider, reply.model, reply.text) == ("gemini", "gemini-x", '{"ok": true}')
    assert (reply.prompt_tokens, reply.completion_tokens) == (12, 7)


def test_gemini_retries_a_busy_answer_then_succeeds() -> None:
    sleeps: list[float] = []
    server = Server(httpx.Response(503, json={"error": "high demand"}), gemini_ok())

    reply = gemini(server, retries=1, sleeps=sleeps).complete(ASK)

    assert reply.text == '{"ok": true}'
    assert len(server.requests) == 2
    assert len(sleeps) == 1


def test_retry_after_header_sets_the_wait_but_is_capped() -> None:
    sleeps: list[float] = []
    server = Server(httpx.Response(429, headers={"Retry-After": "3600"}), gemini_ok())

    gemini(server, retries=1, sleeps=sleeps).complete(ASK)

    assert sleeps == [30.0]


@pytest.mark.parametrize("value", ["inf", "nan", "-5"])
def test_a_retry_after_that_isnt_a_wait_is_ignored(value: str) -> None:
    """Audit fix: `float()` accepted these, so the client slept forever or crashed."""
    sleeps: list[float] = []
    server = Server(httpx.Response(429, headers={"Retry-After": value}), gemini_ok())

    gemini(server, retries=1, sleeps=sleeps).complete(ASK)

    assert len(sleeps) == 1 and 0 < sleeps[0] <= 30


@pytest.mark.parametrize(
    ("step", "reason"),
    [
        (httpx.Response(429, json={"error": "quota"}), "rate_limited"),
        (httpx.Response(500), "server_error"),
        (httpx.Response(503), "server_error"),
        (httpx.ReadTimeout("slow"), "timeout"),
        (httpx.ConnectError("refused"), "connection"),
    ],
)
def test_gemini_cant_answer_now_is_unavailable_after_its_retries(
    step: httpx.Response | Exception, reason: str
) -> None:
    server = Server(step, step)

    with pytest.raises(ProviderUnavailableError) as caught:
        gemini(server, retries=1).complete(ASK)

    assert (caught.value.provider, caught.value.reason) == ("gemini", reason)
    assert len(server.requests) == 2


@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_gemini_setup_problems_are_config_errors_without_retry(status: int) -> None:
    server = Server(httpx.Response(status, json={"error": {"message": "bad"}}))

    with pytest.raises(ProviderConfigError) as caught:
        gemini(server, retries=3).complete(ASK)

    assert len(server.requests) == 1
    assert str(status) in str(caught.value)
    assert KEY not in str(caught.value)


def test_gemini_empty_content_is_an_empty_answer_not_a_crash() -> None:
    server = Server(httpx.Response(200, json={"choices": [{"message": {"content": None}}]}))

    reply = gemini(server).complete(ASK)

    assert reply.text == ""
    assert reply.prompt_tokens is None


def test_ollama_uses_its_own_api_with_json_format_and_reads_tokens() -> None:
    server = Server(
        httpx.Response(
            200,
            json={
                "message": {"role": "assistant", "content": '{"ok": true}'},
                "prompt_eval_count": 40,
                "eval_count": 9,
            },
        )
    )

    reply = ollama(server).complete(ASK)

    request = server.requests[0]
    body = json.loads(request.content)
    assert str(request.url) == "http://ollama.test/api/chat"
    assert "Authorization" not in request.headers
    assert body["format"] == "json" and body["stream"] is False
    assert body["options"]["temperature"] == 0
    assert body["options"]["num_predict"] == 500
    assert body["options"]["num_ctx"] >= 8192
    assert (reply.provider, reply.model) == ("ollama", "qwen2.5:7b")
    assert (reply.prompt_tokens, reply.completion_tokens) == (40, 9)


def ollama_ok() -> httpx.Response:
    return httpx.Response(200, json={"message": {"role": "assistant", "content": "{}"}})


@pytest.mark.parametrize(
    ("characters", "window"),
    [(30, 8192), (20_000, 8192), (40_000, 16384), (80_000, 32768), (500_000, 32768)],
)
def test_ollama_widens_the_window_only_for_long_requests(characters: int, window: int) -> None:
    """A request that fits in 8k keeps 8k (System C's); a long one (System B's single
    prompt) gets 16k or 32k instead of being cut off without an error (M8.5)."""
    server = Server(ollama_ok())
    ollama(server).complete([ChatMessage(role="user", content="x" * characters)])
    assert json.loads(server.requests[0].content)["options"]["num_ctx"] == window


def test_ollama_not_running_is_unavailable() -> None:
    server = Server(httpx.ConnectError("refused"))

    with pytest.raises(ProviderUnavailableError) as caught:
        ollama(server).complete(ASK)

    assert caught.value.reason == "connection"


def test_ollama_model_not_downloaded_is_a_config_error() -> None:
    server = Server(httpx.Response(404, json={"error": "model 'qwen2.5:7b' not found"}))

    with pytest.raises(ProviderConfigError) as caught:
        ollama(server).complete(ASK)

    assert "ollama pull" in str(caught.value)


def test_the_error_keeps_the_whole_wait_the_provider_asked_for() -> None:
    server = Server(*[httpx.Response(429, headers={"Retry-After": "3600"})] * 2)

    with pytest.raises(ProviderUnavailableError) as caught:
        gemini(server, retries=1).complete(ASK)

    assert caught.value.retry_after == 3600.0  # the retry itself still waited only 30 s


def test_gemini_daily_quota_wait_is_read_from_the_answer() -> None:
    # Gemini's OpenAI-style endpoint puts the wait in the body, in a list, as "<seconds>s"
    quota = [
        {
            "error": {
                "code": 429,
                "message": "Generate content requests per day limit exceeded on Free Tier.",
                "details": [
                    {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "60215s"}
                ],
            }
        }
    ]
    server = Server(httpx.Response(429, json=quota), httpx.Response(429, json=quota))
    sleeps: list[float] = []

    with pytest.raises(ProviderUnavailableError) as caught:
        gemini(server, retries=1, sleeps=sleeps).complete(ASK)

    assert caught.value.retry_after == 60215.0
    assert sleeps == [30.0]


def test_an_error_without_a_wait_has_none() -> None:
    server = Server(httpx.Response(503, json={"error": "busy"}))

    with pytest.raises(ProviderUnavailableError) as caught:
        gemini(server, retries=0).complete(ASK)

    assert caught.value.retry_after is None


# The run's time limit reaches into a call (decided 2026-12-14): a dry run took 15 min
# against a 5 min budget, because retries and timeouts ran on inside one step.


class FakeClock:
    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def test_a_call_never_waits_past_the_run_deadline() -> None:
    timeouts: list[object] = []

    def answer(request: httpx.Request) -> httpx.Response:
        timeouts.append(request.extensions["timeout"]["read"])
        return gemini_ok()

    provider = GeminiProvider(
        httpx.Client(transport=httpx.MockTransport(answer)), model="gemini-x", api_key=KEY,
        timeout_seconds=30, retries=0, max_output_tokens=500, sleep=lambda s: None,
    )  # fmt: skip
    with deadline.until(105.0, FakeClock(100.0)):
        provider.complete(ASK)
    assert timeouts == [5.0]


def test_no_attempt_after_the_run_deadline() -> None:
    server = Server(gemini_ok())
    with deadline.until(105.0, FakeClock(110.0)), pytest.raises(ProviderUnavailableError) as caught:
        gemini(server).complete(ASK)
    assert caught.value.reason == "timeout"
    assert server.requests == []


def test_no_retry_wait_past_the_run_deadline() -> None:
    sleeps: list[float] = []
    server = Server(httpx.Response(503, headers={"Retry-After": "20"}), gemini_ok())
    with deadline.until(105.0, FakeClock(100.0)), pytest.raises(ProviderUnavailableError):
        gemini(server, retries=1, sleeps=sleeps).complete(ASK)
    assert sleeps == []
    assert len(server.requests) == 1


@pytest.mark.parametrize(
    "body", [[], ["x"], {"choices": "x"}, {"choices": [None]}, {"message": 3}, "text", 7]
)
def test_an_answer_of_the_wrong_shape_is_an_empty_answer_not_a_crash(body: object) -> None:
    """Audit fix: a list or a string where an object was expected raised AttributeError."""
    assert gemini(Server(httpx.Response(200, json=body))).complete(ASK).text == ""
    assert ollama(Server(httpx.Response(200, json=body))).complete(ASK).text == ""
