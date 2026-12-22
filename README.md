<div align="center">

# راصد · Rasid

**وكيل عربي يجهّز ملف بياناتك للنشر معك، خطوة بخطوة. لا يغيّر شيئًا بدون موافقتك.**

*An Arabic-first agent that gets a dataset ready to publish: it proposes one fix at a time, waits for your approval, and cites the rule behind every decision.*

![Python 3.12](https://img.shields.io/badge/Python-3.12-16493B)
![Streamlit](https://img.shields.io/badge/Streamlit-1.69-A67C2D)
![Works without an API key](https://img.shields.io/badge/API_key-optional-24694F)
![MIT](https://img.shields.io/badge/License-MIT-5C675F)

**العرض المباشر · Live demo:** [rasid-opendata.streamlit.app](https://rasid-opendata.streamlit.app)

<img src="docs/screenshots/03-fix-approval.png" alt="راصد يعرض التغيير قبل وبعد، وينتظر الموافقة، والتقرير بجانبه" width="860">

<img src="docs/demo.gif" alt="جولة كاملة: فحص الملف، ثم الموافقة على الإصلاحات، ثم سؤال عن قاعدة، ثم القرار النهائي" width="860">

</div>

<div dir="rtl">

## المشكلة

قبل نشر أي ملف بيانات مفتوحة، يحتاج أحد أن يتأكد من جودته ومن خلوه من البيانات الشخصية. المراجعة اليدوية بطيئة، ونتيجتها تختلف من شخص لآخر، ويصعب شرح سببها لاحقًا.

## الحل

ترفع ملف CSV، فيفحصه راصد ويبدأ المحادثة بنفسه. يقترح إصلاحًا واحدًا، ويعرض لك قبل وبعد، وينتظر ردك: **نفّذ** أو **تخطَّ** أو **وضّح لي**. بعد كل موافقة يعيد الفحص ويحدّث تقرير الجاهزية أمامك، وفي النهاية تنزّل الملف المصلح والتقرير.

القرار قاعدة ثابتة: **نسبة أخطاء 5% أو أقل، ولا بيانات شخصية**. النموذج اللغوي لا يشارك فيه، والموافقة الأخيرة تبقى لمسؤول البيانات.

## كيف يتصرف الوكيل

- **موافقتك قبل كل تغيير.** لا ينفّذ «كل شيء مرة واحدة» حتى لو طلبت، ويمكنك التراجع عن آخر خطوة.
- **لا يخمّن.** التاريخ `03.09.2026` يُقرأ بطريقتين، فيسألك. ونسبة إتمام 170% يسألك عنها ولا يقترح رقمًا. والقيم الناقصة تبقى لتُكمَل من المصدر.
- **يُظهر أدواته.** كل خطوة تعرض الأداة ونتيجتها، مثل `⚙ mask_personal_data · 5 خلايا`.
- **يستشهد بالمرجع** عند أي سؤال عن القواعد، ويرفض السؤال الذي لا تغطيه الأدلة.
- **يسأل عند الغموض**، أو يحيل الملاحظة إلى مراجعة بشرية.
- **يفرّق بين «قابل للنشر» والتحسينات الاختيارية.** الملف التجريبي يصبح قابلًا للنشر بعد أول خطوة، وما بعدها تحسين.

## وضعان

| | وضع العرض | وضع النموذج |
|---|---|---|
| متى | بدون مفتاح | عند إضافة نموذج في الإعدادات |
| كيف يفهم رسائلك | خطوات ثابتة وعبارات معروفة، **وليس نموذجًا لغويًا** | النموذج يختار الأداة (function calling)، ومدخلاتها تُفحص وتُصحح حتى مرتين |
| ما يُرسل خارجيًا | لا شيء | رسائلك وأسماء الأعمدة وأعداد المشاكل ونصوص الأدلة التجريبية فقط، بعد حجب أرقام الجوال والهوية. لا تُرسل صفوف الملف |
| من يوافق على التغيير | أنت | أنت. لا توجد أداة تسمح للنموذج بالتنفيذ أو التراجع |

## لقطات من الوكيل | Screenshots

| | |
|---|---|
| <img src="docs/screenshots/01-start.png" alt="شاشة البداية" width="420"><br>البداية: ارفع ملفك أو جرّب ملفًا جاهزًا. · *Start: upload a file or try the sample.* | <img src="docs/screenshots/02-agent-opening.png" alt="رسالة الوكيل الأولى" width="420"><br>الوكيل يفحص الملف ويبدأ المحادثة. · *The agent inspects the file and opens the conversation.* |
| <img src="docs/screenshots/04-rule-answer.png" alt="إجابة بمرجع G03.2" width="420"><br>سؤال عن قاعدة، وجوابه بمرجعه G03.2. · *A rule question, answered with its reference.* | <img src="docs/screenshots/05-final-decision.png" alt="القرار النهائي قابل للنشر" width="420"><br>القرار النهائي وتنزيل الملف والتقرير. · *The final decision, with both downloads.* |
| <img src="docs/screenshots/06-mobile-chat.png" alt="المحادثة على الجوال" width="230"><br>المحادثة على الجوال. · *The chat on a phone.* | <img src="docs/screenshots/07-mobile-report.png" alt="تبويب التقرير على الجوال" width="230"><br>تبويب «التقرير» على الجوال. · *The report tab on a phone.* |

حساب التكلفة وزمن الرد ([costs.py](rasid/costs.py)) واختبار التعليمات ([prompts.py](rasid/prompts.py)) من تمارين المقرر موجودة في الكود مع اختباراتها، ولا تظهر في الموقع.

## النتائج

كل الأرقام من مخرجات [دفتر المختبر](notebooks/labs_build_agent_system_course.ipynb).

**البحث في الأدلة، مقاس على 40 سؤالًا.** الاختبارات الآلية في المستودع تعيد إنتاج هذه الأرقام.

| الطريقة | Hit@1 | Hit@5 | MRR | Hit@1 عربي | Hit@1 إنجليزي |
|---|---|---|---|---|---|
| **بالمعنى (الافتراضي)** | **0.88** | 0.97 | 0.91 | **0.81** | 0.95 |
| هجين معدّل | 0.47 | 0.78 | 0.58 | 0.52 | 0.42 |
| هجين، النسخة الأولى | 0.33 | 0.85 | 0.50 | 0.24 | 0.42 |
| بالكلمات BM25 | 0.28 | 0.45 | 0.34 | 0.19 | 0.37 |

تعديل البحث الهجين حسّنه من 0.33 إلى 0.47، لكن البحث بالمعنى وحده بقي الأفضل.

**حلقة التصحيح، مثال توضيحي غير مقاس على نموذج:** ارتفعت الردود الصحيحة من 80% إلى 97%، ولم تصل إلى الهدف 98%.

## التشغيل

يحتاج Python 3.12 أو أحدث.

</div>

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/main.py
```

<div dir="rtl">

أول تشغيل ينزّل نموذج البحث (حوالي 240 ميجابايت). إذا تعذر التنزيل، يعمل راصد بالبحث بالكلمات.

**النموذج اللغوي اختياري.** انسخ `.env.example` إلى `.env`، وعبّئ `BASE_URL` و`API_KEY` و`MODEL`، ثم شغّل `set -a; source .env; set +a` قبل تشغيل التطبيق. يعمل مع أي خدمة متوافقة مع OpenAI، ومع Ollama محليًا بدون مفتاح.

## حدود المشروع

- يكشف أرقام الجوال السعودية وأرقام الهوية فقط، **ولا يكشف أسماء الأشخاص**، مع أن الدليل G02.1 يعدّها بيانات شخصية.
- الأدلة G01 إلى G04 **أدلة تجريبية لأغراض العرض**، وكل البيانات مختلقة.
- نسبة الأخطاء هي الخلايا الخاطئة على كل الخلايا. في الملف التجريبي تساوي 2.62%، بينما السجلات المتأثرة 21.1%. التقرير يعرض النسبتين.
- الملف يُعالَج في ذاكرة الجلسة فقط. هذا عرض تجريبي، فلا ترفع بيانات حقيقية حساسة.
- وضع العرض يفهم العبارات الشائعة فقط، وما عداها يسأل عنه. ولم يُجرَّب وضع النموذج بعد مع نموذج فعلي، بل بردود محاكاة في الاختبارات.
- إذا كانت نتيجة البحث ضعيفة وموضوع السؤال واضحًا، يقرأ الوكيل قاعدة الموضوع مباشرة ويذكر ذلك.
- الدفتر استخدم ردودًا مكتوبة مسبقًا بدل نموذج لغوي، ولم نقِس بعد أداء نموذج فعلي.
- فحص المرجع يتأكد من أن الإجابة تطابق مرجعها، ولا يضمن أن البحث وجد القاعدة الأنسب للسؤال. لذلك تعرض التفاصيل القواعد القريبة. وهو تقديري وقد يفوته النفي.
- بدون نموذج لغوي، قراءة الملاحظات تعتمد على كلمات معروفة، وما عداها ينتظر المراجعة.

**الخطوات القادمة:** كشف الأسماء، وتقييم نموذج لغوي فعلي على الملاحظات، وتوسيع أسئلة التقييم.

## شكر وتقدير

تطوير: ليان القرني — ضمن مقرر «بناء أنظمة وكلاء الذكاء الاصطناعي» في [أكاديمية سدايا](https://sdaia.gov.sa)، بإشراف المدربة أ. لطيفة سعد.

[GitHub](https://github.com/lelesaad) · [LinkedIn](https://www.linkedin.com/in/layan-saad-a3bb59210)

</div>

---

## English

### Problem and solution

Someone has to confirm that an open dataset is clean and free of personal data before it goes out. Done by hand, that review is slow, varies by reviewer, and is hard to explain later.

You upload a CSV; Rasid inspects it and starts the conversation. It proposes one fix, shows the before and after, and waits: approve, skip, or explain. After each approval it re-runs the checks and updates the readiness report beside the chat. At the end you download the fixed file and the report.

The decision is one fixed rule: **error rate of 5% or less, and no personal data**. No language model takes part in it, and a person still gives final approval.

### How the agent behaves

- **Approval before every change.** It declines "do everything at once", and the last step can be undone.
- **It never guesses.** `03.09.2026` can be read two ways, so it asks. A 170% completion rate is flagged and you decide. Missing values stay missing until someone fills them from the source.
- **It shows its tools**: every step lists the tool it ran and the result.
- **It cites the rule** for any question about the guides, and declines what they do not cover.
- **It asks when a request is unclear**, or sends the note to human review.
- **It separates "publishable" from optional improvements.** The sample is publishable after the first step; the rest is polish.

| | Demo mode | Model mode |
|---|---|---|
| When | No API key | `MODEL` is configured |
| Understanding messages | Fixed steps and known phrases, **not a language model** | The model picks a tool by function calling; arguments are validated and repaired up to twice |
| Sent outside | Nothing | Your messages, column names, issue counts and text from the mock guides, with phone and ID numbers removed. Never rows from the file |
| Who approves changes | You | You. No tool lets the model apply or undo anything |

### How it works

```mermaid
flowchart LR
    CSV[CSV file] --> Inspect[Inspect]
    Inspect --> Step{Something to fix?}
    Step -->|clear fix| Propose[Propose with before and after]
    Step -->|uncertain value| Ask[Ask the person]
    Propose --> Person{Person decides}
    Ask --> Person
    Person -->|approve| Apply[Apply only what was shown]
    Person -->|skip| Step
    Apply --> Inspect
    Step -->|nothing left| Policy[Publishing rule] --> Out[Decision, fixed CSV, report]

    Typed[Typed message] --> Route[Known phrases, or model picks a tool]
    Route --> Propose
    Route --> Search[Search guides, check citation]
    Route --> Note[Structured note]
    Route -->|still unclear| Human[Human review]
    Gate[Privacy gate] -.->|guards every model call| Route
```

`rasid/` holds the logic and never imports Streamlit. `app/` holds the interface. The course's cost and latency maths ([costs.py](rasid/costs.py)) and prompt tests ([prompts.py](rasid/prompts.py)) stay in the code with their tests, but are not part of the site.

| Course lab | Where it lives |
|---|---|
| Day 1: cost and latency, prompt tests, retries | `costs.py`, `prompts.py`, `llm.py` |
| Day 2: structured output, repair loop, tools, publishing rule | `schema.py`, `repair.py`, `planner.py`, `fixes.py`, `policy.py` |
| Day 3: Arabic normalisation, search, citations | `normalise.py`, `search.py`, `citations.py` |

### Results

Saved outputs of the [lab notebook](notebooks/labs_build_agent_system_course.ipynb), on 40 questions. The test suite reproduces them.

| Method | Hit@1 | Hit@5 | MRR | Arabic Hit@1 | English Hit@1 |
|---|---|---|---|---|---|
| **Vectors (default)** | **0.88** | 0.97 | 0.91 | **0.81** | 0.95 |
| Hybrid, fixed | 0.47 | 0.78 | 0.58 | 0.52 | 0.42 |
| Hybrid, first version | 0.33 | 0.85 | 0.50 | 0.24 | 0.42 |
| BM25 | 0.28 | 0.45 | 0.34 | 0.19 | 0.37 |

Fixing the hybrid raised it from 0.33 to 0.47, but vectors alone stayed ahead, so they are the default.

The notebook's repair-loop example goes from 80% to 97% valid, just short of its 98% target. Those counts are illustrative, not measured on a model.

### Run it

Python 3.12 or newer. The commands are in the Arabic section above. The first run downloads the search model (about 240 MB); if that fails, Rasid falls back to keyword search.

| Variable | Purpose |
|---|---|
| `BASE_URL` | Any OpenAI-compatible endpoint, or a local Ollama such as `http://127.0.0.1:11434/v1` |
| `API_KEY` | Needed for hosted endpoints only |
| `MODEL` | Model name |
| `LLM_TIMEOUT` | Seconds per request, 20 by default |

All are optional. Without them Rasid runs in demo mode.

```bash
pip install -r requirements-dev.txt
pytest
```

### Deploy to Streamlit Community Cloud

1. At [share.streamlit.io](https://share.streamlit.io), create an app from this repository with `app/main.py` as the main file.
2. In **Advanced settings**, choose Python 3.12.
3. To use a model, add the variables above under **Secrets**. Never commit them.

Apps sleep after about 12 hours without visitors, so open yours before sharing the link.

### Limitations

- Detects Saudi mobile and national ID numbers only, **not people's names**, although guide G02.1 counts them as personal data.
- Guides G01–G04 are mock documents, and all data is invented.
- The error rate is faulty cells over all cells: 2.62% for the sample, while 21.1% of its records have a fault. The report shows both.
- The file is processed in session memory only. This is a demo: do not upload real sensitive data.
- Demo mode understands common phrases and asks about the rest. Model mode has been tested with simulated replies, not yet with a real model.
- When search is weak but the topic of a question is clear, the agent reads that topic's rule directly and says so.
- The notebook used scripted replies instead of a model. A real model has not been evaluated yet.
- The citation check confirms that an answer matches its source, not that search found the best rule for the question, so the details list nearby rules. It is a heuristic and can miss a negation.
- Without a model, notes are read by known keywords. Anything else waits for a person.

**Next:** name detection, evaluating a real model on notes, and a larger question set.

### Credits

Developed by Layan Alqarni — built during the "Building AI Agent Systems" course at [SDAIA Academy](https://sdaia.gov.sa), under the supervision of trainer أ. لطيفة سعد.

The notebook in `/notebooks` is the original lab reference and is kept unchanged. The [MIT license](LICENSE) covers the code in this repository, not the course material in that notebook. IBM Plex Sans Arabic is bundled under the [SIL Open Font License](app/static/fonts/OFL.txt).
