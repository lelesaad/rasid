"""Needs the embedding model (downloaded to .model_cache on first use)."""

import datetime as dt
import json

import pytest

from rasid.answer import answer_question
from rasid.agent import Agent
from rasid.citations import NO_ANSWER, check_answer
from rasid.guides import DATA, all_chunks, questions
from rasid.search import GuideSearch, evaluate, load_encoder

NOTEBOOK = json.loads((DATA / "notebook_results.json").read_text())["search"]


@pytest.mark.parametrize("question, ref", [
    ("مين لازم يوافق قبل نشر الملف؟", "G01.2"), ("كم نسبة الأخطاء المسموحة قبل النشر؟", "G03.1"),
    ("وش يعتبر بيانات شخصية؟", "G02.1"), ("نشرنا ملف وطلع فيه أرقام جوالات، كم عندنا وقت نسحبه؟", "G02.3"),
    ("وش صيغة التاريخ المعتمدة؟", "G03.2")])
def test_suggested_questions_find_the_right_rule(search, question, ref):
    assert search.vector(question, 1)[0][1].ref == ref


@pytest.fixture(scope="module")
def search():
    return GuideSearch([c for c in all_chunks() if c.in_force], load_encoder())


@pytest.mark.parametrize("name, method", [("BM25", "keyword_raw"), ("Vectors", "vector"),
                                          ("Hybrid", "hybrid_original"), ("Hybrid (fixed)", "hybrid")])
def test_reproduces_notebook_scores(search, name, method):
    run, qs, saved = getattr(search, method), questions(), NOTEBOOK[name]
    assert evaluate(run, qs) == {k: saved[k] for k in ("Hit@1", "Hit@5", "MRR")}
    for lang, key in (("ar", "Arabic"), ("en", "English")):
        assert evaluate(run, [q for q in qs if q["lang"] == lang])["Hit@1"] == saved[key]


def test_answers_with_an_accepted_citation(search):
    a = answer_question("كم نسبة الأخطاء المسموحة قبل النشر؟", search, "Vectors")
    assert a.check.refs == ("G03.1",) and a.check.accepted and "5%" in a.text


@pytest.mark.parametrize("question", ["اكتب لي قصيدة عن البحر", "who won the world cup"])
@pytest.mark.parametrize("method", ["Vectors", "Hybrid (fixed)"])
def test_declines_questions_outside_the_guides(search, question, method):
    a = answer_question(question, search, method)
    assert a.text == NO_ANSWER and a.check is None


def test_quoting_any_section_supports_itself(search):
    for c in search.chunks:
        for text in (c.body, c.arabic):
            assert check_answer(f"{text} [{c.ref}]", [c.ref], encoder=search.encoder).accepted, c.ref


def test_unrelated_answer_is_not_supported(search):
    check = check_answer("تُحذف الصفوف المكررة قبل النشر [G04.3]", ["G04.3"], encoder=search.encoder)
    assert check.in_force and not check.supports


@pytest.mark.parametrize("question, ref", [
    ("وش يقول الدليل عن التواريخ؟", "G03.2"), ("وش يقول الدليل عن التكرار؟", "G03.3"),
    ("وش يقول الدليل عن أسماء الجهات؟", "G03.4"), ("كم نسبة الأخطاء المسموحة قبل النشر؟", "G03.1"),
    ("نشرنا ملف وطلع فيه أرقام جوالات، كم عندنا وقت نسحبه؟", "G02.3")])
def test_agent_cites_the_right_rule_with_the_real_search_model(search, question, ref):
    agent = Agent.open("a.csv", b"a,b\nx,\ny,z\n", dt.date(2026, 12, 22), lambda: search)
    agent.say(question)
    assert f"[{ref}]" in agent.messages[-1].text
