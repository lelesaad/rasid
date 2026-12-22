import datetime as dt
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx2
import pytest
from openai import APIStatusError, APITimeoutError

from rasid import costs, prompts
from rasid.answer import answer_question
from rasid.citations import LAB_CASES, LAB_GIVEN, check_answer
from rasid.extract import llm_extractor, rule_extractor
from rasid.guides import all_chunks
from rasid.llm import LLMClient, LLMConfig, LLMError, PIIBlockedError, guard, simulate_route, with_retry
from rasid.repair import LAB_SCENARIOS, run_repair, scripted
from rasid.search import GuideSearch

TODAY = dt.date(2026, 12, 21)
REQUEST = httpx2.Request("POST", "http://test")


def test_lab_citation_cases():
    checks = [check_answer(c["answer"], LAB_GIVEN, c["expected"]) for c in LAB_CASES]
    assert [c.accepted for c in checks] == [True, False, False, False, False]
    assert checks[1].given and not checks[1].in_force  # superseded G13.1
    assert not checks[2].cited and not checks[3].exists
    assert checks[4].in_force and not checks[4].supports


def test_live_check_rejects_changed_number_and_superseded_rule():
    assert not check_answer("خلال 48 ساعة. [G02.3]", ["G02.3"]).supports
    assert check_answer("لا تتجاوز ٥%. [G03.1]", ["G03.1"]).accepted
    old = check_answer("لا تتجاوز 10%. [G13.1]", ["G13.1"])
    assert old.supports and not old.in_force and not old.accepted


def test_every_reference_must_pass():
    assert not check_answer("خلال 24 ساعة [G02.3] [G09.1]", ["G02.3"]).accepted


def test_bm25_alone_still_answers():
    search = GuideSearch([c for c in all_chunks() if c.in_force])
    assert list(search.methods) == ["BM25"]
    assert answer_question("What must the data dictionary include for each column?", search, "BM25").check.accepted
    assert answer_question("؟؟", search, "BM25").check is None


def test_lab_repair_scenarios():
    results = [run_repair(scripted(s)) for s in LAB_SCENARIOS]
    assert [r.outcome for r in results] == ["valid", "repaired", "repaired", "human_review", "repaired"]
    assert [len(r.tries) for r in results] == [1, 2, 3, 3, 2]


@pytest.mark.parametrize("scenario, kind", list(zip(LAB_SCENARIOS, ["date_format", "missing", "pii", "duplicate", "outlier"])))
def test_rules_read_the_lab_messages(scenario, kind):
    issue = run_repair(rule_extractor(scenario["message"], TODAY)).issue
    assert (issue.program_id, issue.issue_type, issue.fix_requested) == (
        scenario["program_id"], kind, scenario["fix_requested"])


def test_relative_date_and_arabic_digits():
    issue = run_repair(rule_extractor("البرنامج P١٠٢٣ يبدأ بكرة وصيغة التاريخ غلط", TODAY)).issue
    assert issue.program_id == "P1023" and issue.start_date == dt.date(2026, 12, 22)


def test_repair_fixes_id_date_and_type():
    result = run_repair(rule_extractor("برنامج ١٠٢٣ بتاريخ 22/12/2026 وصفه فاضي", TODAY))
    assert result.outcome == "repaired" and {f for f, _ in result.tries[0].errors} == {"program_id", "start_date", "issue_type"}
    assert result.issue.program_id == "P1023" and result.issue.start_date == dt.date(2026, 12, 22)


@pytest.mark.parametrize("message", ["السلام عليكم", "السجل حق أمس مو مضبوط", "البرنامج P10234 مكرر", "البرنامج P1023 مكرر بتاريخ 45/13/2026"])
def test_unfixable_reports_go_to_a_person(message):
    result = run_repair(rule_extractor(message, TODAY))
    assert result.outcome == "human_review" and len(result.tries) == 3


class FakeLLM:
    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def chat(self, messages, **_):
        self.seen.append([dict(m) for m in messages])
        return self.replies.pop(0)


def test_model_reply_is_repaired_with_feedback():
    llm = FakeLLM("not json", '```json\n{"program_id":"P١٠٤٥","issue_type":"missing","fix_requested":false}\n```')
    result = run_repair(llm_extractor("البرنامج P1045 ناقص المدينة", TODAY, llm))
    assert result.outcome == "repaired" and result.issue.program_id == "P1045"
    assert "JSON" in llm.seen[1][-1]["content"]


def status_error(code):
    return APIStatusError("x", response=httpx2.Response(code, request=REQUEST), body=None)


@pytest.mark.parametrize("failures, waits", [([], []), ([503], [1]), ([429, 429], [1, 2])])
def test_retry_backs_off(failures, waits):
    pending, slept = [status_error(c) for c in failures], []

    def call():
        if pending:
            raise pending.pop(0)
        return "ok"

    assert with_retry(call, sleep=slept.append) == "ok" and slept == waits


@pytest.mark.parametrize("error, calls", [(status_error(400), 1), (status_error(503), 3), (APITimeoutError(REQUEST), 3)])
def test_retry_gives_up(error, calls):
    count = []

    def call():
        count.append(1)
        raise error

    with pytest.raises(LLMError):
        with_retry(call, sleep=lambda _: None)
    assert len(count) == calls


def test_hosted_model_never_receives_personal_data():
    message = [{"role": "user", "content": "جواله ٠٥٠٠٠٠٠٠٠١ وهويته 1000000001"}]
    sent = guard(message, is_local=False, file_has_pii=False)[0]["content"]
    assert "٠٥" not in sent and "1000000001" not in sent
    with pytest.raises(PIIBlockedError):
        guard(message, is_local=False, file_has_pii=True)
    assert guard(message, is_local=True, file_has_pii=True) == message


def test_fallback_is_blocked_for_files_with_personal_data():
    assert simulate_route([503] * 5, file_has_pii=True).outcome == "blocked"
    assert simulate_route([503] * 5, file_has_pii=False).outcome == "fallback"
    assert simulate_route([503] * 3, file_has_pii=True).outcome == "primary"
    assert simulate_route([400], file_has_pii=False).outcome == "stopped"
    assert [a.wait for a in simulate_route([503] * 5, False).attempts] == [1, 2, 4, 8, None]


@pytest.mark.parametrize("url, key, model, usable, local", [
    ("", "", "", False, None), ("https://api.example.com/v1", "", "m", False, None),
    ("https://api.example.com/v1", "k", "m", True, False), ("http://127.0.0.1:11434/v1", "", "m", True, True),
    ("https://localhost.example.com/v1", "k", "m", True, False)])
def test_config_from_env(monkeypatch, url, key, model, usable, local):
    for name, value in (("BASE_URL", url), ("API_KEY", key), ("MODEL", model), ("LLM_TIMEOUT", "bad")):
        monkeypatch.setenv(name, value)
    config = LLMConfig.from_env()
    assert (config is not None) is usable and (not usable or config.is_local is local)


def test_costs_match_notebook():
    small, large = costs.cost(2000, 299, 250, .10, .40, 20), costs.cost(2000, 299, 250, 3, 15, 20)
    assert (round(small.daily, 2), round(small.monthly, 2)) == (0.26, 5.20)
    assert (round(large.daily, 2), round(large.per_thousand, 3), round(large.monthly, 2)) == (9.29, 4.647, 185.88)
    peak = costs.load(2000, 250, .8, 70, 20)
    assert (round(peak.latency, 2), peak.peak_requests, round(peak.requests_per_second, 2)) == (4.37, 400, 0.11)


def test_prompt_versions_match_notebook():
    assert (prompts.score("V1"), prompts.score("V2"), prompts.approved_version()) == (5, 0, "V1")


def test_model_picks_a_tool_over_http():
    from rasid.planner import choose_tool

    bodies = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            bodies.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            call = {"id": "c", "type": "function", "function": {"name": "propose_fix", "arguments": '{"kind": "duplicate"}'}}
            data = json.dumps({"id": "x", "object": "chat.completion", "created": 0, "model": "m", "choices": [
                {"index": 0, "finish_reason": "tool_calls",
                 "message": {"role": "assistant", "content": None, "tool_calls": [call]}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        llm = LLMClient(LLMConfig(f"http://127.0.0.1:{server.server_port}/v1", "", "m", 5))
        plan = choose_tool("شيل المكرر", llm, ["a"], {"duplicate": 4})
    finally:
        server.shutdown()
    assert plan.tool == "propose_fix" and plan.args.kind == "duplicate"
    offered = {t["function"]["name"] for t in bodies[0]["tools"]}
    assert offered == {"propose_fix", "search_guides", "explain_decision", "record_note", "ask_user"}


def test_client_retries_a_real_http_server():
    statuses, bodies = [503, 200], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            bodies.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            reply = {"id": "x", "object": "chat.completion", "created": 0, "model": "m", "choices": [
                {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": " تم "}}]}
            data = json.dumps(reply).encode()
            self.send_response(statuses.pop(0))
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        llm = LLMClient(LLMConfig(f"http://127.0.0.1:{server.server_port}/v1", "", "m", 5))
        assert llm.chat([{"role": "user", "content": "افحص"}]) == "تم"
    finally:
        server.shutdown()
    assert len(bodies) == 2 and bodies[1]["messages"][0]["content"] == "افحص"
