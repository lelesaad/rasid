"""The agent: proposes one fix at a time and changes data only after a person approves.

Everything here is deterministic. When a language model is configured, planner.py lets it
choose which tool answers a typed message; it can never approve, undo or edit anything.
"""

import datetime as dt
import re
from collections.abc import Callable
from dataclasses import dataclass, field

import pandas as pd

from .answer import answer_question
from .citations import check_answer
from .extract import llm_extractor, rule_extractor
from .fixes import STEPS, TOOLS, Change, Option, Proposal, Question, apply, propose, set_value, typed_value
from .guides import chunk
from .inspect import ISSUE_LABELS, ISSUE_REFS, Report, inspect_dataset, read_csv
from .llm import LLMError
from .normalise import normalise
from .pii import mask_pii
from .planner import choose_tool
from .policy import Decision, decide
from .repair import run_repair
from .search import GuideSearch
from .wording import Note, counted, findings_count, kind_count, note_text

ASK_WHY = "ليش ما ينفع ننشر؟"
ASK_DATES = "وش يقول الدليل عن التواريخ؟"
STRONG_MATCH = 0.45  # below this, a rule chosen by topic is more reliable than the search
CHECKS = (("cited", "في الإجابة مرجع"), ("exists", "المرجع موجود في الأدلة"), ("given", "المرجع من نتائج البحث"),
          ("in_force", "المرجع ساري"), ("supports", "نص المرجع يدعم الإجابة"))


@dataclass(frozen=True)
class Trace:
    """One tool call, shown as a small line that opens."""

    tool: str
    result: str
    details: tuple[str, ...] = ()


@dataclass
class Message:
    role: str  # "agent" or "user"
    text: str  # plain text; references are written as [G03.1]
    traces: tuple[Trace, ...] = ()
    lead: str = ""  # what was just done
    card: Proposal | Question | None = None
    downloads: bool = False


@dataclass(frozen=True)
class Step:
    """An approved change, kept for the report and for undo."""

    kind: str
    changes: tuple[Change, ...]


@dataclass(frozen=True)
class _Snapshot:
    df: pd.DataFrame
    skipped: frozenset[str]
    left: frozenset[tuple[int, str]]
    steps: tuple[Step, ...]
    only: str | None


@dataclass
class Agent:
    file_name: str
    data: pd.DataFrame
    date: dt.date
    search: Callable[[], GuideSearch]
    model: Callable[[], object | None] = lambda: None

    messages: list[Message] = field(default_factory=list)
    pending: Proposal | Question | None = None
    steps: tuple[Step, ...] = ()
    notes: list[Note] = field(default_factory=list)
    unclear: str | None = None  # text that can be sent to human review

    def __post_init__(self) -> None:
        self._original = self.data
        self._skipped: frozenset[str] = frozenset()
        self._left: frozenset[tuple[int, str]] = frozenset()
        self._only: str | None = None
        self._undo: _Snapshot | None = None
        self._asked: Question | None = None  # the question a waiting value came from
        trace = self._inspect()
        if not self.report.findings:
            self._finish((trace,), "فحصت الملف ولم أجد أي ملاحظة.")
            return
        text = f"فحصت الملف ووجدت {findings_count(len(self.report.findings))}"
        if self.report.pii_count:
            text += f"، منها {kind_count('pii', self.report.pii_count)} تمنع النشر."
        elif not self.decision.ready:
            text += f"، ونسبة الأخطاء {self.rate} أعلى من الحد 5% [G03.1]."
        else:
            text += ". الملف قابل للنشر، وإصلاحها تحسين اختياري."
        self._advance((trace,), text)

    @classmethod
    def open(cls, name: str, data: bytes, date: dt.date, search: Callable[[], GuideSearch],
             model: Callable[[], object | None] = lambda: None) -> "Agent":
        return cls(name, read_csv(data), date, search, model)

    # ---------- state ----------

    report: Report = field(init=False)
    decision: Decision = field(init=False)

    @property
    def rate(self) -> str:
        return self.decision.conditions[0].actual

    @property
    def can_undo(self) -> bool:
        return self._undo is not None

    @property
    def has_skipped(self) -> bool:
        return any(propose(kind, self.data, self.report) for kind in STEPS)

    def csv(self) -> bytes:
        return self.data.to_csv(index=False).encode("utf-8-sig")  # the mark makes Excel read Arabic correctly

    def _inspect(self) -> Trace:
        self.report = inspect_dataset(self.data, self._original)
        self.decision = decide(self.report.error_rate, self.report.pii_count)
        return Trace("inspect_file", findings_count(len(self.report.findings)),
                     tuple(f"{ISSUE_LABELS[k]}: {n:,}" for k, n in self.report.counts().items())
                     + (f"نسبة الأخطاء: {self.rate}",))

    # ---------- buttons ----------

    def approve(self) -> None:
        if not isinstance(self.pending, Proposal):
            return
        self._user("نفّذ")
        self._apply(self.pending.kind, self.pending.changes)

    def choose(self, option: Option) -> None:
        """The person settled a question by picking one shown value."""
        if not isinstance(self.pending, Question) or option not in self.pending.options:
            return
        self._user(option.label)
        if len(option.changes) > 1:  # many cells: show them all before changing any
            self._asked, self.pending = self.pending, Proposal(self.pending.kind, option.changes)
            self._say("هذه القيم بعد التحويل. أنفّذ؟", card=self.pending)
        else:
            self._apply(self.pending.kind, option.changes)

    def skip(self) -> None:
        if self.pending is None:
            return
        self._user("اتركها كما هي" if isinstance(self.pending, Question) else "تخطَّ")
        if self._asked:  # declining a typed or converted value returns to its question
            self.pending, self._asked = self._asked, None
            return self._reattach("لم أغيّر شيئًا. نرجع للسؤال.")
        if isinstance(self.pending, Question):
            self._left |= set(self.pending.cells)
            text = "تركتها كما هي، وستبقى في التقرير."
        else:
            self._skipped |= {self.pending.kind}
            text = "تخطيناها بدون أي تغيير."
        self._advance((), text)

    def skip_rest(self) -> None:
        """Leave every remaining question of this type."""
        if self.pending is None:
            return
        self._user("اترك الباقي كله")
        self._skipped |= {self.pending.kind}
        self._advance((), "تركت الباقي كما هو، وسيبقى في التقرير.")

    def explain(self) -> None:
        if self.pending is None:
            return
        self._user("وضّح لي")
        self._explain(self.pending.kind)

    def undo(self) -> None:
        self._user("تراجع عن آخر خطوة")
        if self._undo is None:
            self._reattach("ما عندي خطوة أتراجع عنها.")
            return
        s = self._undo
        undone = self.steps[-1]
        self.data, self._skipped, self._left, self.steps, self._only, self._undo = s.df, s.skipped, s.left, s.steps, s.only, None
        self._advance((Trace("undo_last_step", _cells(undone.changes)), self._inspect()), "رجّعت الملف كما كان قبل آخر خطوة.")

    def resume(self) -> None:
        """Go through everything that was skipped or left out of a single request."""
        self._user("كمّل باقي الخطوات")
        self._skipped, self._left, self._only = frozenset(), frozenset(), None
        self._advance((), "نكمل.")

    def send_to_person(self) -> None:
        if self.unclear is None:
            return
        self._user("أرسلها للمراجعة البشرية")
        self.notes.append(Note(self.unclear, None))
        self.unclear = None
        self._reattach("أضفتها إلى التقرير، وتنتظر مراجعة بشرية.", (Trace("human_review", "ملاحظة واحدة"),))

    # ---------- typed messages ----------

    def say(self, text: str) -> None:
        """Handle a typed message. Approval, skip and undo never go through the model."""
        text = text.strip()
        if not text:
            return
        words = " ".join(re.findall(r"[\w%٪.\-]+", normalise(text)))
        if self.pending and re.fullmatch(_NO, words):
            return self.skip()
        if isinstance(self.pending, Proposal) and re.fullmatch(_YES, words):
            return self.approve()
        if re.fullmatch(_UNDO, words):
            return self.undo()
        if self.pending and re.fullmatch(_EXPLAIN, words):
            return self.explain()
        self._user(mask_pii(text))
        self.unclear = None
        if isinstance(self.pending, Question):
            if value := typed_value(self.pending, text):
                self._asked, self.pending = self.pending, set_value(self.pending, value)
                return self._say("هذه القيمة منك، ولن أكتبها قبل موافقتك.", card=self.pending)
            if re.fullmatch(_YES, words):
                return self._reattach("هذه تحتاج قرارك أنت. اختر قيمة، أو اتركها كما هي.")
        if model := self.model():
            try:
                return self._with_model(text, model)
            except LLMError as e:
                return self._with_rules(text, words, (Trace("model", "غير متاح، فاستخدمت القواعد", (str(e),)),))
        self._with_rules(text, words)

    def _with_rules(self, text: str, words: str, traces: tuple[Trace, ...] = ()) -> None:
        kind = next((k for k, pattern in _KINDS if re.search(pattern, words)), None)
        if re.search(_ALL, words):
            return self._reattach("أحتاج موافقتك على كل خطوة، فلا أنفّذ كل شيء مرة واحدة. نكملها خطوة خطوة.", traces)
        if re.search(_WHY, words) and not re.search(r"دليل|قاعد", words):
            return self._explain_decision(traces)
        if re.search(r"نزل|تحميل|حمل|download", words):
            return self._reattach("تقدر تنزّل الملف والتقرير الآن.", traces, downloads=True)
        asking = bool(re.search(_ASKING, words)) or "؟" in text or "?" in text
        if kind and re.search(_DO, words) and re.match(r"لا |ما (?:ابي|ابغي)", words):
            self._skipped |= {kind}
            if self.pending and self.pending.kind == kind:
                return self._advance(traces, "تمام، لن ألمسها.")
            return self._reattach("تمام، لن ألمسها.", traces)
        if kind and re.search(_DO, words) and not asking:
            return self._jump(kind, bool(re.search(r"\bبس\b|فقط|only", words)), traces)
        if asking:
            return self._answer(text, traces, None, kind)
        self._note(text, traces)

    def _with_model(self, text: str, model) -> None:
        plan = choose_tool(text, model, columns=[str(c) for c in self.data.columns], counts=self.report.counts(),
                           earlier=[m.text for m in self.messages if m.role == "user"][-5:-1])
        if plan is None:
            return self._unsure(text, (Trace("human_review", "لم يختر النموذج أداة صحيحة بعد محاولتي تصحيح"),))
        repaired = (Trace("repair", "صُحّح اختيار الأداة"),) if plan.repairs else ()
        match plan.tool:
            case "propose_fix":
                self._jump(plan.args.kind, plan.args.only, repaired)
            case "search_guides":
                self._answer(plan.args.question, repaired, model)
            case "explain_decision":
                self._explain_decision(repaired)
            case "record_note":
                self._note(text, repaired, model)
            case "ask_user":
                self._reattach(mask_pii(plan.args.question), repaired + (Trace("ask_user", "سؤال توضيحي"),))

    # ---------- tools ----------

    def _apply(self, kind: str, changes: tuple[Change, ...]) -> None:
        was_ready = self.decision.ready
        self._undo = _Snapshot(self.data, self._skipped, self._left, self.steps, self._only)
        self.data = apply(self.data, changes)
        self.steps += (Step(kind, changes),)
        did = Trace(TOOLS[kind] if kind != "outlier" else "set_value", _cells(changes),
                    tuple(_change_line(c) for c in changes[:8]) + (("…",) if len(changes) > 8 else ()))
        traces = (did, self._inspect())
        if self.decision.ready and not was_ready:
            text = "الملف صار قابلًا للنشر، لأن الشرطين تحققا [G03.1] [G02.2]."
            if self.report.findings:
                text += f" بقيت {findings_count(len(self.report.findings))}، وإصلاحها تحسين اختياري."
        else:
            text = f"نسبة الأخطاء الآن {self.rate}."
        self._advance(traces, text, f"تم {title(kind, changes)}.")

    def _jump(self, kind: str, only: bool, traces: tuple[Trace, ...]) -> None:
        if kind not in STEPS:
            return self._reattach(f"لا أكمل هذه القيم بنفسي لأني لا أخمّن. {_MISSING_HELP}", traces)
        self._skipped -= {kind}
        self._left = frozenset(c for c in self._left if c not in {(f.row, f.column) for f in self.report.findings if f.issue_type == kind})
        pending = propose(kind, self.data, self.report)
        if pending is None:
            return self._reattach(f"لا توجد في الملف ملاحظات من نوع «{ISSUE_LABELS[kind]}».", traces)
        self._only = kind if only else None
        self._present(pending, traces, "حاضر." if only else "نبدأ بها.")

    def _answer(self, question: str, traces: tuple[Trace, ...], model, kind: str | None = None) -> None:
        search = self.search()
        method = next(iter(search.methods))
        try:
            answer = answer_question(question, search, method, model)
            if answer.from_model and answer.check and not answer.check.accepted:
                answer = answer_question(question, search, method)  # a rejected answer is replaced by the rule's own text
        except LLMError:
            answer = answer_question(question, search, method)
        how = "البحث بالمعنى" if search.encoder else "البحث بالكلمات فقط، وقد تقل الدقة"
        weak = answer.check is None or not search.encoder or answer.hits[0][0] < STRONG_MATCH
        if weak and (code := ISSUE_REFS.get(kind or "")):
            # Short dialect questions often match the wrong rule, but here the topic is known.
            return self._read_rule(code, "", traces + (Trace("search_guides", "نتيجة ضعيفة", (how, "موضوع السؤال واضح، فقرأت قاعدته مباشرة")),))
        if answer.check is None:
            return self._reattach("لا أجد إجابة عن هذا في الأدلة، ولن أجيب من عندي. اسألني عن الجودة أو البيانات الشخصية أو صيغ الملفات.",
                                  traces + (Trace("search_guides", "لا نتيجة", (how,)),))
        near = [c for score, c in answer.hits if c.ref not in answer.check.refs and score >= 0.6 * answer.hits[0][0]][:2]
        details = (how, "الصياغة من النموذج اللغوي" if answer.from_model else "نص الدليل كما هو",
                   *(f"{'✓' if getattr(answer.check, key) else '✕'} {label}" for key, label in CHECKS),
                   *(f"قاعدة قريبة [{c.ref}]: {c.arabic}" for c in near))
        result = "المرجع ساري ويدعم الإجابة" if answer.check.accepted else "لم نتأكد من المرجع"
        self._reattach(answer.text, traces + (Trace("search_guides", result, details),))

    def _explain_decision(self, traces: tuple[Trace, ...]) -> None:
        failed = [c for c in self.decision.conditions if not c.passed]
        if not failed:
            text = (f"الملف قابل للنشر. نسبة الأخطاء {self.rate} والحد 5% [G03.1]، ولا توجد بيانات شخصية [G02.2]. "
                    f"وتبقى خطوة واحدة عندكم: {chunk('G01.2').arabic} [G01.2]")
        else:
            reasons = {"G02.2": f"فيه {kind_count('pii', self.report.pii_count)}", "G03.1": f"نسبة الأخطاء فيه {self.rate}"}
            text = "الملف غير قابل للنشر بعد. " + " ".join(f"{reasons[c.ref]}. {chunk(c.ref).arabic} [{c.ref}]" for c in failed)
        self._reattach(text, traces + (Trace("check_policy", "قابل للنشر" if not failed else "غير قابل للنشر بعد",
                                             tuple(f"{'✓' if c.passed else '✕'} {c.name}: {c.actual}، والحد {c.allowed}"
                                                   for c in self.decision.conditions)),))

    def _explain(self, kind: str) -> None:
        if code := ISSUE_REFS.get(kind):
            self._read_rule(code, _HOW[kind])
        else:
            self._reattach(_HOW[kind])

    def _read_rule(self, code: str, then: str, traces: tuple[Trace, ...] = ()) -> None:
        quote = f"{chunk(code).arabic} [{code}]"
        check = check_answer(quote, [code])  # a word-for-word quote supports itself; it must exist and be in force
        checked = "المرجع ساري ويدعم الإجابة" if check.exists and check.in_force else "لم نتأكد من المرجع"
        self._reattach(f"{quote} {then}", traces + (Trace("read_rule", checked, (f"قرأت المرجع [{code}] كما هو",)),))

    def _note(self, text: str, traces: tuple[Trace, ...], model=None) -> None:
        """Turn a described problem into a structured note, or ask when it is unclear."""
        result = run_repair(llm_extractor(text, self.date, model) if model else rule_extractor(text, self.date))
        if result.issue is None:
            return self._unsure(text, traces)
        note = Note(mask_pii(text), result.issue)
        self.notes.append(note)
        repairs = len(result.tries) - 1
        trace = Trace("record_note", "ملاحظة واحدة", (f"مرات التصحيح: {repairs}",) if repairs else ())
        self._reattach(f"سجّلتها في التقرير: {note_text(note)}. لم أغيّر شيئًا في الملف.", traces + (trace,))

    def _unsure(self, text: str, traces: tuple[Trace, ...]) -> None:
        self.unclear = mask_pii(text)
        self._reattach("لم أفهم طلبك تمامًا. هل تسأل عن قاعدة، أم تصف مشكلة في الملف؟ إن كانت مشكلة فاذكر نوعها، "
                       "مثل: تاريخ أو تكرار أو قيمة ناقصة. أو اختر من الأزرار.", traces)

    # ---------- conversation ----------

    def _advance(self, traces: tuple[Trace, ...], text: str, lead: str = "") -> None:
        """Present the next step, or wrap up."""
        for kind in (self._only,) if self._only else STEPS:
            if kind not in self._skipped and (pending := propose(kind, self.data, self.report, self._left)):
                return self._present(pending, traces, text, lead)
        self._finish(traces, text, lead)

    def _present(self, pending: Proposal | Question, traces: tuple[Trace, ...], text: str, lead: str = "") -> None:
        self.pending, self._asked = pending, None
        if isinstance(pending, Proposal):
            what = title(pending.kind, pending.changes)
            question = (f"التالي: {what}. أنفّذ؟" if self.messages else "نبدأ بحجبها؟" if pending.kind == "pii" else f"نبدأ ب{what}؟")
        else:
            again = any(_QUESTIONS[pending.kind] in m.text for m in self.messages)
            question = "وهذه مثلها، ما القرار؟" if again else _QUESTIONS[pending.kind]
            if pending.kind == "outlier":
                traces += (Trace(TOOLS["outlier"], "تحتاج قرارك"),)
        self._say(f"{text} {question}", traces, lead, pending)

    def _finish(self, traces: tuple[Trace, ...], text: str, lead: str = "") -> None:
        self.pending = self._asked = None
        left = self.report.counts()
        if self.decision.ready:
            end = "النتيجة: قابل للنشر.\nالشرطان متحققان [G03.1] [G02.2]، وتبقى موافقة مسؤول البيانات [G01.2].\n"
            if left:
                end += f"وهذه تحسينات اختيارية لا تمنع النشر: {_listing(left)}."
        else:
            blocked = [c for c in self.decision.conditions if not c.passed]
            end = "النتيجة: غير قابل للنشر بعد.\n" + " ".join(
                f"{c.name} {c.actual}، والحد {c.allowed} [{c.ref}]." for c in blocked) + f"\nبقي في الملف: {_listing(left)}."
        if left.get("missing"):
            end += f" {_MISSING_HELP}"
        self._say(f"{text}\n{end}", traces, lead, downloads=True)

    def _reattach(self, text: str, traces: tuple[Trace, ...] = (), downloads: bool = False) -> None:
        """Reply, then bring the waiting step back under the newest message."""
        self._say(text, traces, card=self.pending, downloads=downloads)

    def _say(self, text: str, traces: tuple[Trace, ...] = (), lead: str = "",
             card: Proposal | Question | None = None, downloads: bool = False) -> None:
        for m in self.messages:
            if m.card is card and card is not None:
                m.card = None
            m.downloads = False
        self.messages.append(Message("agent", text.strip(), traces, lead, card, downloads))

    def _user(self, text: str) -> None:
        self.messages.append(Message("user", text))


# ---------- wording ----------

_MISSING_HELP = "القيم الناقصة تُكمَل من المصدر."
_QUESTIONS = {
    "date_format": "هذا التاريخ يُقرأ بأكثر من طريقة أو غير واضح، ولن أخمّن. ما الصحيح؟",
    "name_variant": "للاسم كتابتان بالتكرار نفسه. أيهما المعتمدة؟",
    "outlier": "هذه القيمة شاذة، ولا أعرف الصحيحة ولن أخمّنها. ماذا تريد؟ إن كانت القيمة الصحيحة عندك من المصدر فاكتبها هنا.",
}
_HOW = {
    "pii": "أستبدل كل رقم بكلمة «محجوب»، ولا ألمس بقية الخلية.",
    "duplicate": "أبقي أول نسخة من السجل وأحذف المطابقة لها فقط.",
    "date_format": "أحوّل التاريخ إذا كانت له قراءة واحدة فقط، وأسألك عن غيره.",
    "name_variant": "أستخدم كتابة موجودة في ملفك، ولا أكتب اسمًا من عندي.",
    "outlier": "القيمة خارج المدى المنطقي أو بعيدة جدًا عن بقية العمود. هذا فحص عام وليس له مرجع في الأدلة، لذلك القرار لك.",
}


def title(kind: str, changes: tuple[Change, ...]) -> str:
    n = len(changes)
    if kind == "outlier":
        return "تفريغ خلية واحدة" if changes[0].after == "" else "تعديل قيمة واحدة"
    return {"pii": "حجب", "duplicate": "حذف", "date_format": "توحيد", "name_variant": "توحيد كتابة"}[kind] + " " + kind_count(kind, n)


def _cells(changes: tuple[Change, ...]) -> str:
    if changes[0].after is None:
        return kind_count("record", len(changes))
    return counted(len(changes), "خلية واحدة", "خليتان", "خلايا", "خلية", "خلية")


def _change_line(c: Change) -> str:
    if c.after is None:
        return f"السجل {c.row + 1}: حُذف، {c.before}"
    return f"السجل {c.row + 1}، {c.column}: {c.before} ← {c.after or 'فارغة'}"


def _listing(counts: dict[str, int]) -> str:
    return "، و".join(f"{ISSUE_LABELS[k]} ({n:,})" for k, n in counts.items())


# ---------- intents, matched against normalised text ----------

_YES = r"(?:نعم|ايوه?|ايه|اي|تمام|اوكي?|موافق|نفذ(?:ها|ه)?|ابدا|يلا|اكيد|yes|ok|okay)(?: (?:نفذ(?:ها)?|موافق|تمام|يلا|ابدا))?"
_NO = r"(?:لا|تخطي?|تخطا?ها|لا تنفذ(?:ها)?|لا شكرا|بعدين|اتركها(?: كما هي)?|خلها|skip|no)"
_UNDO = r"(?:تراجع|ارجع|رجع(?:ها)?|الغ(?:ي|ها)?|undo)(?: (?:عن )?(?:اخر )?(?:خطوه|تغيير|التغيير|الخطوه))?"
_EXPLAIN = r"(?:وضح|اشرح|كيف يعني|ما فهمت|وش يعني)(?: لي| اكثر)*"
_ALL = r"(?:نفذ|اصلح|صلح|سو|عدل) (?:كل|الكل|الجميع)|كلها مره وحده|كل شي"
_WHY = r"(?:ليش|لماذا|ليه|وش|ما|هل|متي|why|can).*(?:ننشر|انشر|النشر|ينشر|جاهز|قابل|publish)"
_ASKING = r"^(?:وش|ايش|ما|ماذا|هل|كم|كيف|متي|مين|من|ليش|لماذا|ليه|اين|وين|what|how|when|who|why|can|is|does)\b"
_DO = r"وحد|احجب|حجب|احذف|حذف|امسح|صحح|اصلح|صلح|حول|عدل|رتب|عالج|كمل|راجع|fix|mask|remove"
_KINDS = (("pii", r"شخصي|جوال|هوي|pii"), ("duplicate", r"مكرر|تكرار"), ("date_format", r"تاريخ|تواريخ|date"),
          ("name_variant", r"اسم|اسما|جهات|name"), ("outlier", r"شاذ|نسب|outlier"), ("missing", r"ناقص|فارغ|فاضي|missing"))
