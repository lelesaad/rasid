"""Answer a question from the guides, with a model or by quoting the best section."""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from .citations import NO_ANSWER, CitationCheck, check_answer
from .llm import LLMClient
from .search import GuideSearch, Hit

# Refuses nearly all off-topic questions; also refuses 2 of the 40 lab questions.
MIN_RELEVANCE = 0.30

RULES = (
    "أجب من المقاطع فقط وبجملة أو جملتين. اذكر الرقم المرجعي بين قوسين مربعين بعد كل معلومة، مثل [G01.1]. "
    f"إذا لم تجد الإجابة في المقاطع فاكتب فقط: {NO_ANSWER}"
)


@dataclass(frozen=True)
class Answer:
    text: str
    hits: tuple[Hit, ...]
    check: CitationCheck | None  # None when the guides do not cover the question
    from_model: bool


def answer_question(question: str, search: GuideSearch, method: str,
                    llm: LLMClient | None = None, k: int = 5) -> Answer:
    hits = tuple(search.methods[method](question, k))
    relevant = bool(hits) and (search.encoder is None or search.vector(question, 1)[0][0] >= MIN_RELEVANCE)
    if not relevant:
        return Answer(NO_ANSWER, hits, None, False)

    text = _ask_model(question, hits, llm) if llm else _quote(question, hits[0])
    if text.strip().rstrip(".") == NO_ANSWER.rstrip("."):
        return Answer(NO_ANSWER, hits, None, llm is not None)
    check = check_answer(text, given=[c.ref for _, c in hits], encoder=search.encoder)
    return Answer(text, hits, check, llm is not None)


def _quote(question: str, hit: Hit) -> str:
    chunk = hit[1]
    arabic = re.search(r"[\u0600-\u06FF]", question)
    return f"{chunk.arabic if arabic else chunk.body} [{chunk.ref}]"


def _ask_model(question: str, hits: Sequence[Hit], llm: LLMClient) -> str:
    passages = "\n".join(f"[{c.ref}] {c.body}" for _, c in hits)
    return llm.chat([
        {"role": "system", "content": RULES},
        {"role": "user", "content": f"المقاطع:\n{passages}\n\nالسؤال: {question}"},
    ])
