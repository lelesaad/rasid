"""Model mode: the language model picks a tool for a typed message (function calling).

It is sent the person's messages, column names and issue counts, never rows or values.
Answering a rule question (answer.py) also sends text from the mock guides.
No tool here changes data: `propose_fix` only opens a step that a person must approve.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

MAX_REPAIRS = 2


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProposeFix(_Args):
    """Open one fixing step for the person to approve. Use when they ask to fix something."""

    kind: Literal["pii", "duplicate", "date_format", "name_variant", "outlier", "missing"]
    only: bool = Field(default=False, description="True if they want this step and nothing else")


class SearchGuides(_Args):
    """Look up a publishing rule. Use for any question about rules, limits, formats or approvals."""

    question: str = Field(min_length=2, max_length=300, description="The question in the person's language")


class ExplainDecision(_Args):
    """Say whether this file can be published now, and why."""


class RecordNote(_Args):
    """Record a problem the person describes in the file, without changing anything."""


class AskUser(_Args):
    """Ask one short clarifying question in Arabic when the request is unclear."""

    question: str = Field(min_length=2, max_length=300)


TOOLS: dict[str, type[_Args]] = {
    "propose_fix": ProposeFix, "search_guides": SearchGuides, "explain_decision": ExplainDecision,
    "record_note": RecordNote, "ask_user": AskUser,
}
SYSTEM = (
    "You are Rasid, an assistant that helps a person prepare a CSV for publishing. Always answer by calling exactly one tool. "
    "You cannot change data, approve a step or undo one; the person does that with buttons. "
    "Never claim that something was changed. Never state a rule yourself: call search_guides. "
    "Never suggest a value for a cell. If the request is unclear, call ask_user."
)


@dataclass(frozen=True)
class Plan:
    tool: str
    args: _Args
    repairs: int


def tool_schemas() -> list[dict]:
    return [{"type": "function", "function": {
        "name": name, "description": model.__doc__, "parameters": model.model_json_schema()}} for name, model in TOOLS.items()]


def choose_tool(text: str, model, columns: Sequence[str], counts: dict[str, int], earlier: Sequence[str] = ()) -> Plan | None:
    """Return a validated tool call, or None if two repairs did not produce one."""
    facts = json.dumps({"columns": list(columns), "issue_counts": counts}, ensure_ascii=False)
    messages = [{"role": "system", "content": f"{SYSTEM}\nThe file: {facts}"},
                *({"role": "user", "content": m} for m in earlier), {"role": "user", "content": text}]
    for attempt in range(MAX_REPAIRS + 1):
        name, arguments = model.call_tool(messages, tool_schemas())
        try:
            if name not in TOOLS:
                raise ValueError(f"Call one of: {', '.join(TOOLS)}")
            return Plan(name, TOOLS[name].model_validate_json(arguments or "{}"), attempt)
        except ValidationError as e:
            problem = "; ".join(f"{'.'.join(map(str, x['loc'])) or 'arguments'}: {x['msg']}" for x in e.errors())
        except ValueError as e:
            problem = str(e)
        messages.append({"role": "user", "content": f"The tool call was not valid. {problem}. Call one tool again."})
    return None
