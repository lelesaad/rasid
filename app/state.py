"""Session state and shared resources."""

import datetime as dt
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st

from rasid.agent import Agent
from rasid.guides import all_chunks
from rasid.llm import LLMClient, LLMConfig, LLMError
from rasid.search import Encoder, GuideSearch, load_encoder

DATA = Path(__file__).resolve().parent.parent / "data"
SAMPLE = "training_programs.csv"
MODEL_WAIT_SECONDS = 20
MAX_MODEL_REQUESTS = 20  # per visitor session, so a public demo cannot drain the API key


# ---------- current file ----------

def today() -> dt.date:
    """Today where the visitor is, not where the server is."""
    try:
        return dt.datetime.now(ZoneInfo(st.context.timezone)).date()
    except (KeyError, TypeError, ValueError):
        return dt.date.today()


def current() -> Agent | None:
    return st.session_state.get("agent")


def load(name: str, data: bytes) -> None:
    """Start the agent on a file. The file lives in this session's memory and nowhere else."""
    agent = Agent.open(name, data, today(), guide_search, llm)
    clear()
    st.session_state.agent = agent


def load_sample() -> None:
    load(SAMPLE, (DATA / SAMPLE).read_bytes())


def clear() -> None:
    for key in ("agent", "view", "seen_steps"):
        st.session_state.pop(key, None)
    # A new key gives the uploader a fresh, empty state, which also releases the uploaded file.
    st.session_state.upload_round = st.session_state.get("upload_round", 0) + 1


# ---------- models ----------

@st.cache_resource(show_spinner=False, ttl=3600)
def _encoder() -> "tuple[Future[Encoder], float]":
    """The model being loaded, and when loading began."""
    return ThreadPoolExecutor(1).submit(load_encoder), time.monotonic()


def warm_up() -> None:
    """Start loading the search model in the background on the first visit."""
    _encoder()


@st.cache_resource(show_spinner=False, max_entries=2)
def _search(has_encoder: bool, _enc: Encoder | None) -> GuideSearch:
    return GuideSearch([c for c in all_chunks() if c.in_force], _enc)


def guide_search() -> GuideSearch:
    """Vector search if the model loads in time; keyword search otherwise."""
    try:
        future, started = _encoder()
        # A stalled download costs one wait in total, not one on every click.
        encoder = future.result(timeout=max(0, MODEL_WAIT_SECONDS - (time.monotonic() - started)))
    except Exception:  # offline, slow download or out of memory: the demo must still work
        encoder = None
    return _search(encoder is not None, encoder)


@st.cache_resource(show_spinner=False)
def _client(config: LLMConfig) -> LLMClient:
    return LLMClient(config)


class SessionModel:
    """The configured model with a request limit for this visit."""

    def __init__(self, client: LLMClient):
        self._client = client

    def chat(self, *args, **kwargs) -> str:
        self._count()
        return self._client.chat(*args, **kwargs)

    def call_tool(self, *args, **kwargs) -> tuple[str, str]:
        self._count()
        return self._client.call_tool(*args, **kwargs)

    @staticmethod
    def _count() -> None:
        used = st.session_state.get("model_requests", 0)
        if used >= MAX_MODEL_REQUESTS:
            raise LLMError("انتهت طلبات النموذج لهذه الزيارة.")
        st.session_state.model_requests = used + 1


def llm() -> SessionModel | None:
    """The configured model, or None in demo mode or once the session limit is used up."""
    config = LLMConfig.from_env()
    if config is None or st.session_state.get("model_requests", 0) >= MAX_MODEL_REQUESTS:
        return None
    return SessionModel(_client(config))


def model_name() -> str | None:
    """Shown as the mode label; None means demo mode."""
    return LLMConfig.from_env().model if llm() else None
