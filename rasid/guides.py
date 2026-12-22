"""The mock guides and section chunking (notebook: Day 3, Labs 1-2)."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


@dataclass(frozen=True)
class Chunk:
    ref: str
    page: str
    title: str
    heading: str
    body: str
    lang: str
    status: str
    arabic: str  # Arabic rendering for display; never indexed, so scores match the notebook

    @property
    def text(self) -> str:
        """The text that is indexed: title, heading, then the rule."""
        return f"{self.title}. {self.heading}. {self.body}"

    @property
    def in_force(self) -> bool:
        return self.status == "in force"


@cache
def all_chunks() -> tuple[Chunk, ...]:
    """One chunk per guide section, superseded sections included."""
    pages = json.loads((DATA / "guides.json").read_text(encoding="utf-8"))["pages"]
    return tuple(
        Chunk(s["ref"], p["page"], p["title"], s["heading"], s["text"], p["lang"], p["status"],
              s.get("arabic", s["text"]))
        for p in pages for s in p["sections"]
    )


def chunk(ref: str) -> Chunk | None:
    return next((c for c in all_chunks() if c.ref == ref), None)


def questions() -> list[dict]:
    lines = (DATA / "questions.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]
