"""The structured form of a reported data issue (notebook: Day 2, Lab 1)."""

import datetime as dt
from typing import Literal, get_args

from pydantic import BaseModel, Field

IssueType = Literal["missing", "duplicate", "name_variant", "date_format", "pii",
                    "outlier", "invalid_value", "other", "encoding_issue"]
ISSUE_TYPES: tuple[str, ...] = get_args(IssueType)


class QualityIssue(BaseModel):
    # [0-9], not \d: \d also accepts Arabic-Indic digits
    program_id: str | None = Field(default=None, pattern=r"^P[0-9]{4}$")
    start_date: dt.date | None = None
    issue_type: IssueType
    fix_requested: bool
