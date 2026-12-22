"""Validate, repair up to twice, then hand over to a person (notebook: Day 2, Lab 2)."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from pydantic import ValidationError

from .normalise import to_western_digits
from .schema import QualityIssue

MAX_REPAIRS = 2

# Receives the attempt number and the previous repair message; returns a dict or JSON text.
Extractor = Callable[[int, str], dict | str]


@dataclass(frozen=True)
class Try:
    reply: dict | str
    errors: tuple[tuple[str, str], ...]  # (field, rule)


@dataclass(frozen=True)
class RepairResult:
    tries: tuple[Try, ...]
    issue: QualityIssue | None

    @property
    def outcome(self) -> str:
        if self.issue is None:
            return "human_review"
        return "valid" if len(self.tries) == 1 else "repaired"


def run_repair(extract: Extractor, max_repairs: int = MAX_REPAIRS) -> RepairResult:
    tries: list[Try] = []
    feedback = ""
    for attempt in range(max_repairs + 1):
        reply = extract(attempt, feedback)
        try:
            data = _parse(reply)
            issue = QualityIssue.model_validate(data)
            tries.append(Try(data, ()))
            return RepairResult(tuple(tries), issue)
        except ValidationError as e:
            errors = tuple((str(x["loc"][0]) if x["loc"] else "reply", x["msg"]) for x in e.errors())
            tries.append(Try(data, errors))
        except ValueError:
            errors = (("reply", "Reply must be one JSON object"),)
            tries.append(Try(reply, errors))
        feedback = repair_message(errors)
    return RepairResult(tuple(tries), None)


def repair_message(errors: tuple[tuple[str, str], ...]) -> str:
    lines = [f"Field: {name}\nRule: {rule}" for name, rule in errors]
    return "\n".join([*lines, "Reply with the corrected JSON only."])


def _parse(reply: dict | str) -> dict:
    if isinstance(reply, str):
        match = re.search(r"\{.*\}", reply, re.S)  # models often wrap JSON in a code fence
        reply = json.loads(match.group()) if match else json.loads(reply)
    if not isinstance(reply, dict):
        raise ValueError("not an object")
    return {k: to_western_digits(v) if isinstance(v, str) else v for k, v in reply.items()}


# The notebook's five scripted model replies.
LAB_SCENARIOS = (
    {"message": "البرنامج P1023 يبدأ بكرة بس تاريخه مكتوب بصيغة غلط وأبي تصححه",
     "program_id": "P1023", "fix_requested": True, "attempts": ["date_format"]},
    {"message": "البرنامج P1045 ناقص اسم المدينة",
     "program_id": "P1045", "fix_requested": False, "attempts": ["missing_city", "missing"]},
    {"message": "البرنامج P1078 فيه رقم جوال في عمود التواصل احجبه",
     "program_id": "P1078", "fix_requested": True, "attempts": ["phone_number", "personal_data", "pii"]},
    {"message": "البرنامج P1102 مكرر مرتين في الملف",
     "program_id": "P1102", "fix_requested": False, "attempts": ["repeated"]},
    {"message": "نسبة الإتمام في البرنامج P1009 طالعة 170% صححها",
     "program_id": "P1009", "fix_requested": True, "attempts": ["wrong_value", "outlier"]},
)


def scripted(scenario: dict) -> Extractor:
    def extract(attempt: int, _: str) -> dict:
        kinds = scenario["attempts"]
        return {"program_id": scenario["program_id"], "start_date": "2026-12-22",
                "issue_type": kinds[min(attempt, len(kinds) - 1)], "fix_requested": scenario["fix_requested"]}
    return extract
