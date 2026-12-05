"""The model server, behind a two-method protocol.

``LlamaServerClient`` speaks the OpenAI-compatible chat endpoint of ``llama-server`` over plain
httpx. ``FakeClient`` plays scripted answers so nothing in the test suite needs a model.

The server runs one slot, so whoever generates holds ``slot()`` for the whole job (a report is
three calls). A second job does not queue behind it: it gets ``LLMBusy`` within a second, which
the API reports instead of silently doubling every wait.
"""

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import PurePath
from typing import Protocol
from urllib.parse import urlsplit

import httpx

from ..live import settings

DEFAULT_URL = "http://127.0.0.1:8081"
DEFAULT_MODEL = "scoutiq-llm"
DEFAULT_TIMEOUT = 180.0
TEMPERATURE, SEED = 0.2, 7  # the server default of 0.8 is far too loose for copying numbers
BUSY_AFTER = 1.0  # seconds to wait for the slot before giving up
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class LLMError(Exception):
    """The call failed or its answer is unusable: timeout, non-200, empty, cut short, not JSON."""


class LLMBusy(Exception):
    """Another job holds the single generation slot."""


class LLMClient(Protocol):
    model: str
    local: bool

    def health(self) -> dict:
        """``{"ok": bool, "state": "ready" | "loading" | "down", "model": str | None}``"""

    def complete_json(self, messages: list[dict], schema: dict, max_tokens: int = 400) -> dict:
        """The parsed JSON object the model answered with. Raises ``LLMError``."""


_slot = threading.Lock()


@contextmanager
def slot() -> Iterator[None]:
    if not _slot.acquire(timeout=BUSY_AFTER):
        raise LLMBusy("The model is busy with another report.")
    try:
        yield
    finally:
        _slot.release()


class LlamaServerClient:
    def __init__(self, url: str = DEFAULT_URL, model: str = DEFAULT_MODEL, api_key: str = "",
                 timeout: float = DEFAULT_TIMEOUT, transport: httpx.BaseTransport | None = None):
        self.url = url.rstrip("/")
        self.configured_model = self.model = model
        self.local = (urlsplit(self.url).hostname or "") in LOCAL_HOSTS
        self.last_stats: dict = {}  # usage and timings of the latest call, for the benchmark
        # The key travels as a header only. It is never part of a URL, a log line or an API answer.
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._http = httpx.Client(base_url=self.url, headers=headers, transport=transport,
                                  timeout=httpx.Timeout(timeout, connect=3.0))

    def health(self) -> dict:
        try:
            r = self._http.get("/health", timeout=3.0)
            if r.status_code == 404:  # a hosted OpenAI-compatible API has no /health
                r = self._http.get("/v1/models", timeout=5.0)
        except httpx.HTTPError:
            return {"ok": False, "state": "down", "model": None}
        if r.status_code == 200:
            self.model = self._served_model()
            return {"ok": True, "state": "ready", "model": self.model}
        # 503 "Loading model": the file is still being read. Calling that "down" makes people
        # restart a server that was about to be ready.
        if r.status_code == 503 and "loading" in r.text.lower():
            return {"ok": False, "state": "loading", "model": None}
        return {"ok": False, "state": "down", "model": None}

    def _served_model(self) -> str:
        """The file the server actually loaded, when it says so. The alias stays the same when
        someone swaps the model, and the report cache must not."""
        try:
            path = self._http.get("/props", timeout=3.0).json().get("model_path")
        except (httpx.HTTPError, ValueError, AttributeError):
            path = None
        if isinstance(path, str) and path:
            return PurePath(path.replace("\\", "/")).stem
        return self.configured_model

    def complete_json(self, messages: list[dict], schema: dict, max_tokens: int = 400) -> dict:
        body = {
            "model": self.configured_model, "messages": messages,
            "temperature": TEMPERATURE, "seed": SEED, "max_tokens": max_tokens, "stream": False,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "answer", "strict": True, "schema": schema}},
        }
        try:
            r = self._http.post("/v1/chat/completions", json=body)
        except httpx.TimeoutException as exc:
            raise LLMError("The model did not answer in time.") from exc
        except httpx.HTTPError as exc:
            raise LLMError(f"The model server cannot be reached ({type(exc).__name__}).") from exc
        if r.status_code != 200:
            raise LLMError(f"The model server answered HTTP {r.status_code}.")
        try:
            payload = r.json()
            choice = payload["choices"][0]
            content = choice["message"]["content"]
        except (ValueError, LookupError, TypeError) as exc:
            raise LLMError("The model server sent an unexpected response.") from exc
        self.last_stats = {"usage": payload.get("usage") or {}, "timings": payload.get("timings") or {}}
        # The grammar guarantees valid JSON only if the object was finished: max_tokens cuts it short.
        if choice.get("finish_reason") != "stop":
            raise LLMError(f"The answer was cut short (finish_reason {choice.get('finish_reason')}).")
        if not isinstance(content, str) or not content.strip():
            raise LLMError("The model returned an empty answer.")
        try:
            data = json.loads(content)
        except ValueError as exc:
            raise LLMError("The model's answer is not valid JSON.") from exc
        if not isinstance(data, dict):
            raise LLMError("The model's answer is not a JSON object.")
        return data


class FakeClient:
    """Scripted answers, in order. An ``Exception`` entry is raised instead of returned."""

    def __init__(self, responses: list[dict | Exception] | None = None, state: str = "ready",
                 model: str = "fake-model", local: bool = True):
        self.responses = list(responses or [])
        self.state, self.model, self.local = state, model, local
        self.calls: list[dict] = []

    def health(self) -> dict:
        ok = self.state == "ready"
        return {"ok": ok, "state": self.state, "model": self.model if ok else None}

    def complete_json(self, messages: list[dict], schema: dict, max_tokens: int = 400) -> dict:
        self.calls.append({"messages": messages, "schema": schema, "max_tokens": max_tokens})
        if not self.responses:
            raise LLMError("FakeClient has no scripted answer left.")
        answer = self.responses.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


_override: LLMClient | None = None
_built: tuple[tuple, LlamaServerClient] | None = None


def use(client: LLMClient | None) -> None:
    """Replace the client for the whole process (tests, scripts); ``None`` restores the default."""
    global _override
    _override = client


def get_client() -> LLMClient:
    """The configured server. Rebuilt only when the settings change, so the connection is reused."""
    global _built
    if _override is not None:
        return _override
    try:
        timeout = float(settings.get("SCOUTIQ_LLM_TIMEOUT") or DEFAULT_TIMEOUT)
    except ValueError:
        timeout = DEFAULT_TIMEOUT
    key = (settings.get("SCOUTIQ_LLM_URL") or DEFAULT_URL, settings.get("SCOUTIQ_LLM_MODEL") or DEFAULT_MODEL,
           settings.get("SCOUTIQ_LLM_API_KEY"), timeout)
    if _built is None or _built[0] != key:
        _built = (key, LlamaServerClient(*key))
    return _built[1]
