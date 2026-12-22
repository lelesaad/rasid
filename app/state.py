"""Session state and shared resources."""

import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import streamlit as st

from rasid.guides import all_chunks
from rasid.inspect import Report, inspect_dataset, read_csv
from rasid.llm import LLMClient, LLMConfig
from rasid.search import Encoder, GuideSearch, load_encoder

DATA = Path(__file__).resolve().parent.parent / "data"
SAMPLES = {"training_programs.csv": "ملف البرامج التدريبية", "training_programs_clean.csv": "النسخة السليمة منه"}
MODEL_WAIT_SECONDS = 20
MAX_MODEL_REQUESTS = 20  # per visitor session, so a public demo cannot drain the API key


# ---------- current file ----------

@st.cache_data(show_spinner=False)
def sample_report(name: str) -> Report:
    return inspect_dataset(read_csv((DATA / name).read_bytes()))


def load_sample(name: str = "training_programs.csv") -> None:
    st.session_state.file_name, st.session_state.report = name, sample_report(name)


def load_upload(name: str, data: bytes) -> None:
    """Inspect an upload. Only the findings are kept, never the file."""
    st.session_state.report = inspect_dataset(read_csv(data))
    st.session_state.file_name = name


def current() -> tuple[str, Report] | None:
    report = st.session_state.get("report")
    return (st.session_state.file_name, report) if report else None


# ---------- guided tour ----------

TOUR = (
    ("views/inspection.py", "فحصنا ملفًا تجريبيًا فيه 123 سجلًا. كل ملاحظة تحدد السجل والعمود والسبب."),
    ("views/decision.py", "قاعدة ثابتة تقرر، لا نموذج لغوي. الجودة مقبولة، لكن وجود بيانات شخصية يوقف النشر."),
    ("views/ask.py", "نسأل الدليل عن النسبة المسموحة، فتأتي الإجابة بمرجعها، ثم تمر على خمسة فحوص قبل قبولها."),
    ("views/report.py", "بلاغ بالعامية يتحول إلى سجل منظم. وما يتعذر فهمه يذهب إلى شخص يراجعه."),
)


def start_tour() -> None:
    load_sample()
    st.session_state.tour = 0
    for key in ("ask_result", "report_result"):
        st.session_state.pop(key, None)


def in_tour(step: int) -> bool:
    return st.session_state.get("tour") == step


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


