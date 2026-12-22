<div align="center">

# راصد · Rasid

**هل ملفك جاهز للنشر؟ راصد يعطيك القرار وسببه.**

*Arabic-first checks that decide whether an open dataset is ready to publish, and cite the rule behind the decision.*

![Python 3.12](https://img.shields.io/badge/Python-3.12-16493B)
![Streamlit](https://img.shields.io/badge/Streamlit-1.69-A67C2D)
![Works without an API key](https://img.shields.io/badge/API_key-optional-24694F)
![MIT](https://img.shields.io/badge/License-MIT-5C675F)

**العرض المباشر · Live demo:** _يُضاف الرابط بعد النشر · link to be added after deployment_

<img src="docs/demo.gif" alt="راصد: رفع الملف، ثم تقرير الجاهزية، ثم سؤال عن القواعد، ثم إضافة ملاحظة، ثم التقرير بعد إصلاح الملف" width="860">

</div>

<div dir="rtl">

## المشكلة

قبل نشر أي ملف بيانات مفتوحة، يحتاج أحد أن يتأكد من جودته ومن خلوه من البيانات الشخصية. المراجعة اليدوية بطيئة، ونتيجتها تختلف من شخص لآخر، ويصعب شرح سببها لاحقًا.

## الحل

راصد يفحص الملف ويحدد كل ملاحظة بسجلها وعمودها، ثم يطبق قاعدة ثابتة: **نسبة أخطاء 5% أو أقل، ولا بيانات شخصية**. النموذج اللغوي لا يشارك في القرار، والموافقة الأخيرة تبقى لمسؤول البيانات.

## كيف تستخدمه

1. ارفع ملف CSV، أو اضغط «جرّب بملف جاهز».
2. اقرأ **تقرير الجاهزية**: القرار، وأساسه بالمراجع، والمطلوب إصلاحه مع معاينة للسجلات المتأثرة. ما يمنع النشر يظهر أولًا ومفتوحًا.
3. نزّل التقرير ملف HTML واحدًا يعمل بدون إنترنت ويُطبع PDF.

بجانب التقرير تسأل عن القواعد فتأتي الإجابة بمرجعها، أو تضيف ملاحظة بالعامية فيحولها راصد إلى بند منظم. الملاحظة غير الواضحة تنتظر مراجعة بشرية، والملاحظات لا تغيّر القرار.

| التقرير | المطلوب إصلاحه | على الجوال |
|---|---|---|
| <img src="docs/screenshots/report.png" alt="تقرير الجاهزية وفيه القرار وأساسه" width="380"> | <img src="docs/screenshots/fixes.png" alt="معاينة السجلات المتأثرة والخلايا الخاطئة مظللة" width="380"> | <img src="docs/screenshots/mobile-report.png" alt="التقرير على شاشة الجوال" width="150"> |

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

Rasid inspects the file, points at the exact record and column of every finding, and applies one fixed rule: **error rate of 5% or less, and no personal data**. No language model takes part in the decision, and a person still gives final approval.

### Use it

1. Upload a CSV, or click «جرّب بملف جاهز» to load the sample.
2. Read the **readiness report**: the decision, the rules behind it, and what to fix, with a preview of the affected rows. Whatever blocks publishing comes first, already open.
3. Download the report as one HTML file that works offline and prints to PDF.

Next to the report you can ask about the rules and get a cited answer, or add a note in everyday Arabic that becomes a structured entry. Unclear notes wait for a person, and notes never change the decision.

### How it works

```mermaid
flowchart LR
    CSV[CSV file] --> Inspect[Normalise and inspect]
    Inspect --> Policy{Error rate ≤ 5%<br/>and no personal data?}
    Policy --> Report[Readiness report]
    Report --> File[HTML / PDF]
    Report -->|ready| Approver[Data officer approves]
    Report -->|not ready| Fix[Fix and inspect again]

    Q[Question] --> Search[Search the guides] --> Answer[Quote, or model answer]
    Answer --> Check[Five citation checks] --> Report

    Note[Arabic note] --> Extract[Rules, or model]
    Extract --> Valid{Valid entry?}
    Valid -->|yes| Report
    Valid -->|no, up to 2 repairs| Extract
    Valid -->|still no| Human[Waits for a person]

    Gate[Privacy gate] -.->|guards every model call| Answer
    Gate -.-> Extract
```

`rasid/` holds the logic and never imports Streamlit. `app/` holds the interface. The course's cost and latency maths ([costs.py](rasid/costs.py)) and prompt tests ([prompts.py](rasid/prompts.py)) stay in the code with their tests, but are not part of the site.

| Course lab | Where it lives |
|---|---|
| Day 1: cost and latency, prompt tests, retries | `costs.py`, `prompts.py`, `llm.py` |
| Day 2: structured output, repair loop, publishing rule | `schema.py`, `repair.py`, `policy.py` |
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

All are optional. Without them, Rasid quotes the guides and reads notes with rules.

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
- The notebook used scripted replies instead of a model. A real model has not been evaluated yet.
- The citation check confirms that an answer matches its source, not that search found the best rule for the question, so the details list nearby rules. It is a heuristic and can miss a negation.
- Without a model, notes are read by known keywords. Anything else waits for a person.

**Next:** name detection, evaluating a real model on notes, and a larger question set.

### Credits

Developed by Layan Alqarni — built during the "Building AI Agent Systems" course at [SDAIA Academy](https://sdaia.gov.sa), under the supervision of trainer أ. لطيفة سعد.

The notebook in `/notebooks` is the original lab reference and is kept unchanged. The [MIT license](LICENSE) covers the code in this repository, not the course material in that notebook. IBM Plex Sans Arabic is bundled under the [SIL Open Font License](app/static/fonts/OFL.txt).
