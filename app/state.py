"""Session state and shared resources."""

import datetime as dt
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st

from rasid.guides import all_chunks
from rasid.llm import LLMClient, LLMConfig
from rasid.report import Inspection, inspect_file
from rasid.search import Encoder, GuideSearch, load_encoder

DATA = Path(__file__).resolve().parent.parent / "data"
SAMPLE, FIXED_SAMPLE = "training_programs.csv", "training_programs_clean.csv"
MODEL_WAIT_SECONDS = 20
MAX_MODEL_REQUESTS = 20  # per visitor session, so a public demo cannot drain the API key


# ---------- current file ----------

def today() -> dt.date:
    """Today where the visitor is, not where the server is."""
    try:
        return dt.datetime.now(ZoneInfo(st.context.timezone)).date()
    except (KeyError, TypeError, ValueError):
        return dt.date.today()


def current() -> Inspection | None:
    return st.session_state.get("inspection")


def load(name: str, data: bytes) -> None:
    """Inspect a file. Only the result is kept, never the file."""
    found = inspect_file(name, data, today())
    clear()
    st.session_state.inspection = found


def load_sample(name: str = SAMPLE) -> None:
    load(name, (DATA / name).read_bytes())


def clear() -> None:
    for key in ("inspection", "notes", "note_status", "answer"):
        st.session_state.pop(key, None)
    # A new key gives the uploader a fresh, empty state.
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


def llm() -> LLMClient | None:
    """The configured model, or None in demo mode or once the session limit is used up."""
    config = LLMConfig.from_env()
    if config is None or st.session_state.get("model_requests", 0) >= MAX_MODEL_REQUESTS:
        return None
    return _client(config)


def count_model_request() -> None:
    st.session_state.model_requests = st.session_state.get("model_requests", 0) + 1
