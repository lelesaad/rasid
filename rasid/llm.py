"""One client for hosted and local models, with retry and a hard stop on personal data.

(notebook: Day 1, Lab 2 and Lab 3-4)
"""

import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlparse

from .pii import redact_pii

RETRYABLE = frozenset({408, 429, 500, 502, 503, 504})


class LLMError(RuntimeError):
    """The model could not answer. The message is safe to show."""


class PIIBlockedError(LLMError):
    """A file containing personal data was about to go to a hosted model."""


@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    api_key: str
    model: str
    timeout: float = 20.0

    @property
    def is_local(self) -> bool:
        return urlparse(self.base_url).hostname in {"localhost", "127.0.0.1", "::1"}

    @classmethod
    def from_env(cls) -> "LLMConfig | None":
        """Return None (demo mode) unless a model and a usable endpoint are configured."""
        base_url, api_key, model = (os.getenv(k, "").strip() for k in ("BASE_URL", "API_KEY", "MODEL"))
        try:
            timeout = float(os.getenv("LLM_TIMEOUT") or 20)
        except ValueError:
            timeout = 20.0
        config = cls(base_url, api_key, model, timeout)
        return config if base_url and model and (api_key or config.is_local) else None


def with_retry[T](call: Callable[[], T], max_attempts: int = 3, base_delay: float = 1.0,
                  sleep: Callable[[float], None] = time.sleep) -> T:
    """Retry temporary failures with exponential backoff; stop at once on anything else."""
    for attempt in range(max_attempts):
        try:
            return call()
        except Exception as e:
            temporary = getattr(e, "status_code", None) in RETRYABLE or _is_connection_error(e)
            if not temporary:
                raise LLMError("رفض مزوّد النموذج الطلب. تحقق من إعدادات الاتصال.") from e
            if attempt == max_attempts - 1:
                raise LLMError("النموذج لا يستجيب الآن. جرّب بعد قليل.") from e
            sleep(base_delay * 2**attempt)
    raise ValueError("max_attempts must be at least 1")


def _is_connection_error(error: Exception) -> bool:
    from openai import APIConnectionError  # includes timeouts

    return isinstance(error, (APIConnectionError, TimeoutError, ConnectionError))


class LLMClient:
    def __init__(self, config: LLMConfig):
        from openai import OpenAI

        self.config = config
        self._client = OpenAI(base_url=config.base_url, api_key=config.api_key or "not-needed",
                              timeout=config.timeout, max_retries=0)

    def chat(self, messages: list[dict[str, str]], *, file_has_pii: bool = False) -> str:
        """Send a chat request. Hosted models never see a PII file or an unredacted message."""
        messages = guard(messages, is_local=self.config.is_local, file_has_pii=file_has_pii)
        response = with_retry(lambda: self._client.chat.completions.create(
            model=self.config.model, messages=messages, temperature=0))
        content = response.choices[0].message.content if response.choices else None
        if not content:
            raise LLMError("أعاد النموذج ردًا فارغًا. جرّب مرة أخرى.")
        return content.strip()


    def call_tool(self, messages: list[dict[str, str]], tools: list[dict]) -> tuple[str, str]:
        """Ask the model to pick one tool. Returns its name and raw JSON arguments ("" if it picked none)."""
        messages = guard(messages, is_local=self.config.is_local, file_has_pii=False)
        response = with_retry(lambda: self._client.chat.completions.create(
            model=self.config.model, messages=messages, tools=tools, tool_choice="auto", temperature=0))
        calls = response.choices[0].message.tool_calls if response.choices else None
        return (calls[0].function.name, calls[0].function.arguments) if calls else ("", "")


def guard(messages: list[dict[str, str]], *, is_local: bool, file_has_pii: bool) -> list[dict[str, str]]:
    """The privacy gate every request passes through."""
    if is_local:
        return messages
    if file_has_pii:
        raise PIIBlockedError("الملف فيه بيانات شخصية، ولا يُرسل إلى نموذج خارجي.")
    return [{**m, "content": redact_pii(m["content"])} for m in messages]


@dataclass(frozen=True)
class Attempt:
    status: int
    wait: float | None  # seconds until the next attempt


@dataclass(frozen=True)
class RouteResult:
    attempts: tuple[Attempt, ...]
    outcome: str  # "primary", "fallback", "blocked" or "stopped"


def simulate_route(errors: list[int], file_has_pii: bool, max_attempts: int = 5,
                   base_delay: float = 1.0) -> RouteResult:
    """Replay the notebook's local-then-hosted routing without calling or waiting.

    Unlike the notebook, the fallback is really blocked when the file has personal data.
    """
    attempts = []
    for i in range(max_attempts):
        status = errors[i] if i < len(errors) else 200
        retry = status in RETRYABLE and i < max_attempts - 1
        attempts.append(Attempt(status, base_delay * 2**i if retry else None))
        if status == 200:
            return RouteResult(tuple(attempts), "primary")
        if status not in RETRYABLE:
            return RouteResult(tuple(attempts), "stopped")
    return RouteResult(tuple(attempts), "blocked" if file_has_pii else "fallback")
