"""The agent's behaviour: it proposes, a person decides, and nothing changes silently."""

import datetime as dt

import pandas as pd
import pytest
from conftest import ROOT

from rasid.agent import Agent
from rasid.fixes import Proposal, Question, read_date
from rasid.guides import all_chunks
from rasid.inspect import inspect_dataset
from rasid.llm import LLMError, guard
from rasid.pii import MASKED, find_pii, hide_pii
from rasid.search import GuideSearch

SAMPLE = (ROOT / "data" / "training_programs.csv").read_bytes()
KEYWORDS = GuideSearch([c for c in all_chunks() if c.in_force], None)


def start(data: bytes = SAMPLE, model=None) -> Agent:
    return Agent.open("file.csv", data, dt.date(2026, 12, 22), lambda: KEYWORDS, lambda: model)


def last(agent: Agent):
    return agent.messages[-1]


def tools(agent: Agent) -> list[str]:
    return [t.tool for t in last(agent).traces]


def reach(agent: Agent, kind: str, card: type) -> Agent:
    """Approve proposals and leave questions until the wanted step."""
    while not (agent.pending and agent.pending.kind == kind and isinstance(agent.pending, card)):
        assert agent.pending, f"never reached {kind}"
        agent.approve() if isinstance(agent.pending, Proposal) else agent.skip()
    return agent


def test_opens_the_conversation_with_the_blocking_step():
    agent = start()
    assert "34 ملاحظة" in last(agent).text and "5 أرقام شخصية تمنع النشر" in last(agent).text
    assert agent.pending.kind == "pii" and len(agent.pending.changes) == 5 and tools(agent) == ["inspect_file"]
    assert not any(find_pii(c.before) or find_pii(c.after) for c in agent.pending.changes)


def test_nothing_changes_before_approval():
    agent = start()
    agent.explain()
    agent.say("ليش ما ينفع ننشر؟")
    agent.say("وحّد أسماء الجهات بس")
    agent.say("نفذ الكل")
    assert agent.data.equals(agent._original) and not agent.steps


def test_approve_changes_only_the_shown_cells_and_rechecks():
    agent = start()
    before, shown = agent.data, {(c.row, c.column) for c in agent.pending.changes}
    agent.approve()
    changed = {(r, c) for c in before.columns for r in before.index if before.at[r, c] != agent.data.at[r, c]}
    assert changed == shown and agent.report.pii_count == 0 and agent.decision.ready
    assert tools(agent) == ["mask_personal_data", "inspect_file"] and "قابلًا للنشر" in last(agent).text
    assert agent.pending.kind == "duplicate"


def test_typed_yes_approves_and_typed_no_skips():
    agent = start()
    agent.say("نعم")
    assert len(agent.steps) == 1
    agent.say("لا")
    assert len(agent.steps) == 1 and agent.pending.kind == "date_format"


def test_skip_leaves_the_data_and_the_decision():
    agent = start()
    agent.skip()
    assert agent.data.equals(agent._original) and not agent.decision.ready and agent.pending.kind == "duplicate"
    while agent.pending:
        agent.skip()
    assert "غير قابل للنشر بعد" in last(agent).text and agent.has_skipped
    agent.resume()
    assert agent.pending.kind == "pii"


def test_undo_restores_the_last_step_only():
    agent = start()
    agent.approve()
    masked = agent.data
    agent.approve()
    assert len(agent.data) == 119
    agent.undo()
    assert agent.data.equals(masked) and len(agent.steps) == 1 and agent.pending.kind == "duplicate"
    agent.say("تراجع")
    assert agent.data.equals(masked) and "ما عندي خطوة" in last(agent).text


def test_ambiguous_dates_are_asked_never_guessed():
    agent = reach(start(), "date_format", Proposal)
    assert len(agent.pending.changes) == 5 and agent.pending.unclear == ("03.09.2026", "2026-13-05")
    agent.approve()
    assert isinstance(agent.pending, Question) and [o.label for o in agent.pending.options] == ["2026-09-03", "2026-03-09"]
    agent.choose(agent.pending.options[0])
    assert agent.data.at[86, "start_date"] == "2026-09-03"
    assert agent.pending.finding.value == "2026-13-05"
    agent.skip()
    assert agent.data.at[114, "start_date"] == "2026-13-05"


@pytest.mark.parametrize("value, options, certain", [
    ("14/03/2026", ("2026-03-14",), True), ("7 أبريل 2026", ("2026-04-07",), True), ("٢٠٢٦/٠٥/٠٩", ("2026-05-09",), True),
    ("05/05/2026", ("2026-05-05",), True), ("03/09/2026", ("2026-09-03", "2026-03-09"), False),
    ("2026-13-05", ("2026-05-13",), False), ("31/02/2026", (), False), ("05/07/1447", (), False), ("قريبًا", (), False)])
def test_reading_dates(value, options, certain):
    assert read_date(value) == (options, certain)


def test_a_column_of_ambiguous_dates_is_one_question_then_a_preview():
    rows = "".join(f"k{i},0{i}/0{i + 1}/2026\n" for i in range(1, 6))
    agent = start(f"id,date\n{rows}".encode())
    assert [o.label for o in agent.pending.options] == ["اليوم أولًا", "الشهر أولًا"]
    agent.choose(agent.pending.options[0])
    assert isinstance(agent.pending, Proposal) and len(agent.pending.changes) == 5 and not agent.steps
    agent.approve()
    assert agent.data["date"].tolist()[0] == "2026-02-01" and not agent.report.findings


def test_outlier_asks_the_person_and_offers_no_number():
    agent = reach(start(), "outlier", Question)
    assert agent.pending.finding.value == "170" and [o.label for o in agent.pending.options] == ["فرّغ الخلية"]
    assert "لن أخمّنها" in last(agent).text
    agent.say("70")
    assert isinstance(agent.pending, Proposal) and agent.data.at[8, "completion_rate"] == "170"
    agent.skip()  # declining returns to the question
    assert isinstance(agent.pending, Question) and agent.data.at[8, "completion_rate"] == "170"
    agent.say("القيمة 70%")
    agent.approve()
    assert agent.data.at[8, "completion_rate"] == "70"


def test_tied_spellings_are_a_question():
    agent = start("id,city\na,جدة\nb,جده\nc,أبها\nd,أبها\ne,الرياض\nf,الرياض\ng,جدة\nh,جده\n".encode())
    assert isinstance(agent.pending, Question) and {o.label for o in agent.pending.options} == {"جدة", "جده"}


def test_masked_cells_create_no_new_findings():
    rows = [("a", "أحمد", "0500000001"), ("a", "أحمد", "0500000002"), ("b", "سارة", "٠٥٠٠٠٠٠٠٠٣"), ("b", "سارة", "٠٥٠٠٠٠٠٠٠٣")]
    original = pd.DataFrame(rows, columns=["id", "name", "contact"])
    before = inspect_dataset(original)
    masked = original.assign(contact=original["contact"].map(hide_pii))
    assert set(masked["contact"]) == {MASKED}
    after = inspect_dataset(masked, original)
    quality = [f for f in before.findings if f.issue_type != "pii"]
    # The real duplicate stays; the two people who differ only by number do not become one.
    assert after.findings == quality and [f.row for f in quality] == [3]
    assert inspect_dataset(masked).findings == []


def test_masking_the_sample_keeps_every_other_finding():
    agent = start()
    others = [f for f in agent.report.findings if f.issue_type != "pii"]
    agent.approve()
    assert agent.report.findings == others


def test_record_numbers_stay_those_of_the_original_file():
    agent = reach(start(), "date_format", Proposal)
    assert len(agent.data) == 119 and agent.pending.changes[0].row + 1 == 22


def test_rule_question_gets_a_cited_answer_and_keeps_the_step_waiting():
    agent = start()
    agent.say("وش يقول الدليل عن التواريخ؟")
    assert "[G03.2]" in last(agent).text and last(agent).traces[-1].result == "المرجع ساري ويدعم الإجابة"
    assert last(agent).card is agent.pending and agent.pending.kind == "pii"
    assert sum(m.card is not None for m in agent.messages) == 1


def test_why_question_cites_the_failed_rule():
    agent = start()
    agent.say("ليش ما ينفع ننشر؟")
    assert "[G02.2]" in last(agent).text and "[G03.1]" not in last(agent).text


def test_off_topic_question_is_refused():
    agent = start()
    agent.say("كم سعر الذهب اليوم؟")
    assert "لا أجد إجابة" in last(agent).text


def test_single_request_does_only_that_step():
    agent = start()
    agent.say("وحّد أسماء الجهات بس")
    assert agent.pending.kind == "name_variant"
    agent.approve()
    assert agent.pending is None and len(agent.steps) == 1 and agent.has_skipped
    assert "غير قابل للنشر بعد" in last(agent).text


def test_refusing_a_step_in_words_does_not_open_it():
    agent = start()
    agent.say("لا تحذف المكرر")
    assert agent.pending.kind == "pii"
    agent.approve()
    assert agent.pending.kind == "date_format"


def test_missing_values_are_never_filled():
    agent = start()
    agent.say("كمّل القيم الناقصة")
    assert "لا أخمّن" in last(agent).text and agent.pending.kind == "pii"


def test_unclear_message_asks_then_goes_to_a_person():
    agent = start()
    agent.say("السجل حق أمس مو مضبوط")
    assert "لم أفهم" in last(agent).text and agent.unclear and not agent.notes
    agent.send_to_person()
    assert agent.notes[0].issue is None
    agent.say("كلمني على 0500000001")
    assert not any(find_pii(n.text) for n in agent.notes)
    assert not any(find_pii(m.text) for m in agent.messages)


def test_described_problem_becomes_a_note():
    agent = start()
    agent.say("برنامج ١٠٤٥ خانة المدينة فيه فاضية")
    assert agent.notes[0].issue.program_id == "P1045" and agent.data.equals(agent._original)


def test_ending_separates_the_decision_from_optional_improvements():
    agent = start()
    while agent.pending:
        agent.approve() if isinstance(agent.pending, Proposal) else agent.skip()
    text = last(agent).text
    assert "النتيجة: قابل للنشر" in text and "تحسينات اختيارية لا تمنع النشر" in text and last(agent).downloads
    fixed = pd.read_csv(pd.io.common.BytesIO(agent.csv()), dtype=str, keep_default_na=False)
    assert len(fixed) == 119 and not find_pii(agent.csv().decode("utf-8-sig"))


def test_clean_file_finishes_at_once():
    agent = start((ROOT / "data" / "training_programs_clean.csv").read_bytes())
    assert agent.pending is None and last(agent).downloads and "قابل للنشر" in last(agent).text


# ---------- model mode ----------

class FakeModel:
    def __init__(self, *calls):
        self.calls, self.seen = list(calls), []

    def call_tool(self, messages, tools):
        self.seen.append(messages)
        call = self.calls.pop(0)
        if isinstance(call, Exception):
            raise call
        return call

    def chat(self, messages, **_):
        raise LLMError("offline")


def test_model_opens_a_step_but_cannot_change_data():
    agent = start(model=FakeModel(("propose_fix", '{"kind":"name_variant","only":true}')))
    agent.say("ودي الأسماء تصير موحدة")
    assert agent.pending.kind == "name_variant" and agent.data.equals(agent._original)


def test_model_receives_no_cell_values():
    model = FakeModel(("explain_decision", "{}"))
    agent = start(model=model)
    agent.say("وين وصلنا")
    sent = str(model.seen)
    assert "completion_rate" in sent and "وين وصلنا" in sent
    header = {str(c) for c in agent.data.columns}
    values = {v for c in agent.data.columns for v in agent.data[c] if len(v) > 3} - header
    assert not [v for v in values if v in sent]
    assert "[رقم جوال محجوب]" in str(guard([{"role": "user", "content": "رقمي 0500000001"}], is_local=False, file_has_pii=False))


def test_invalid_tool_call_is_repaired_then_handed_over():
    agent = start(model=FakeModel(("propose_fix", '{"kind":"everything"}'), ("propose_fix", '{"kind":"duplicate"}')))
    agent.say("شيل النسخ")
    assert agent.pending.kind == "duplicate" and tools(agent)[0] == "repair"
    agent = start(model=FakeModel(("", ""), ("delete_file", "{}"), ("propose_fix", "not json")))
    agent.say("سو شيء")
    assert "لم أفهم" in last(agent).text and agent.unclear


def test_approval_never_reaches_the_model():
    model = FakeModel()
    agent = start(model=model)
    agent.say("نعم")
    agent.say("تراجع")
    assert not model.seen and agent.data.equals(agent._original)


def test_model_failure_falls_back_to_the_rules():
    agent = start(model=FakeModel(LLMError("متوقف")))
    agent.say("ليش ما ينفع ننشر؟")
    assert "[G02.2]" in last(agent).text and tools(agent)[0] == "model"
