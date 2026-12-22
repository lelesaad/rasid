<div align="center">

# راصد · Rasid

**هل ملفك جاهز للنشر؟ راصد يعطيك القرار وسببه.**

*Arabic-first checks that decide whether an open dataset is ready to publish, and cite the rule behind the decision.*

![Python 3.12](https://img.shields.io/badge/Python-3.12-16493B)
![Streamlit](https://img.shields.io/badge/Streamlit-1.69-A67C2D)
![Works without an API key](https://img.shields.io/badge/API_key-optional-24694F)
![MIT](https://img.shields.io/badge/License-MIT-5C675F)

**العرض المباشر · Live demo:** _يُضاف الرابط بعد النشر · link to be added after deployment_

<img src="docs/demo.gif" alt="جولة راصد: فحص الملف، ثم قرار النشر، ثم سؤال الدليل، ثم تسجيل بلاغ" width="860">

</div>

<div dir="rtl">

## المشكلة

قبل نشر أي ملف بيانات مفتوحة، يحتاج أحد أن يتأكد من جودته ومن خلوه من البيانات الشخصية. المراجعة اليدوية بطيئة، ونتيجتها تختلف من شخص لآخر، ويصعب شرح سببها لاحقًا.

## الحل

راصد يفحص الملف ويحدد كل ملاحظة بسجلها وعمودها، ثم يطبق قاعدة ثابتة: **نسبة أخطاء 5% أو أقل، ولا بيانات شخصية**. النموذج اللغوي لا يشارك في القرار، والموافقة الأخيرة تبقى لمسؤول البيانات.

## الصفحات

| الصفحة | ماذا تفعل | من المقرر |
|---|---|---|
| فحص الملف | نواقص، وتكرار، وصيغ تواريخ، وقيم شاذة، وأسماء بأكثر من شكل، وأرقام جوال وهوية | اليوم 3، المختبر 1 |
| قرار النشر | نتيجة كل شرط مع مرجعه G03.1 وG02.2 | اليوم 2، المختبر 3/4 |
| اسأل الدليل | بحث بالمعنى أو بالكلمات أو هجين، وخمسة فحوص للاستشهاد | اليوم 3، المختبرات 2 إلى 4 |
| بلاغ مشكلة | تحويل رسالة بالعامية إلى سجل منظم، وتصحيح حتى مرتين، ثم مراجعة بشرية | اليوم 2، المختبران 1 و2 |
| الأداء والتكلفة | حاسبة للتكلفة وزمن الرد وساعة الذروة | اليوم 1، المختبر 1 |
| الحوكمة | اختبار نسختين من التعليمات، ومنع إرسال البيانات الشخصية إلى نموذج خارجي | اليوم 1، المختبر 3-4 |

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
- نسبة الأخطاء هي الخلايا الخاطئة على كل الخلايا. في الملف التجريبي تساوي 2.62%، بينما السجلات المتأثرة 21.1%. الصفحة تعرض النسبتين.
- الدفتر استخدم ردودًا مكتوبة مسبقًا بدل نموذج لغوي، ولم نقِس بعد أداء نموذج فعلي.
- فحص «يدعم الإجابة» تقديري، وقد يفوته النفي.
- بدون نموذج لغوي، قراءة البلاغات تعتمد على كلمات معروفة، وما عداها يذهب للمراجعة.

**الخطوات القادمة:** كشف الأسماء، وتقييم نموذج لغوي فعلي على البلاغات، وتوسيع أسئلة التقييم.

## شكر وتقدير

تطوير: ليان القرني — ضمن مقرر «بناء أنظمة وكلاء الذكاء الاصطناعي» في [أكاديمية سدايا](https://sdaia.gov.sa)، بإشراف المدربة أ. لطيفة سعد.

[GitHub](https://github.com/lelesaad) · [LinkedIn](https://www.linkedin.com/in/layan-saad-a3bb59210)

</div>

---

## English

### Problem and solution

Someone has to confirm that an open dataset is clean and free of personal data before it goes out. Done by hand, that review is slow, varies by reviewer, and is hard to explain later.

Rasid inspects the file, points at the exact record and column of every finding, and applies one fixed rule: **error rate of 5% or less, and no personal data**. No language model takes part in the decision, and a person still gives final approval.

| Page | What it does | Course lab |
|---|---|---|
| Inspect | Missing values, duplicates, date formats, outliers, name variants, Saudi mobile and ID numbers | Day 3, Lab 1 |
| Decide | Pass or fail for each condition, citing G03.1 and G02.2 | Day 2, Lab 3/4 |
| Ask the guides | Vector, keyword and hybrid search, with five citation checks | Day 3, Labs 2–4 |
| Report an issue | Free-text Arabic to a validated record, up to two repairs, then human review | Day 2, Labs 1–2 |
| Cost and speed | Calculator for cost, latency and peak load | Day 1, Lab 1 |
| Governance | Prompt version tests, and a block on sending personal data to hosted models | Day 1, Lab 3-4 |

### How it works

```mermaid
flowchart LR
    CSV[CSV file] --> Inspect[Normalise and inspect]
    Inspect --> Policy{Error rate ≤ 5%<br/>and no personal data?}
    Policy -->|yes| Approver[Data officer approves]
    Policy -->|no| Fix[Fix and inspect again]

    Q[Question] --> Search[Search the guides]
    Search --> Answer[Quote, or model answer]
    Answer --> Check{Five citation checks}
    Check --> Shown[Accepted or rejected]

    Msg[Arabic report] --> Extract[Rules, or model]
    Extract --> Valid{Valid record?}
    Valid -->|yes| Ticket[Structured issue]
    Valid -->|no, up to 2 repairs| Extract
    Valid -->|still no| Human[Human review]

    Gate[Privacy gate] -.->|guards every model call| Answer
    Gate -.-> Extract
```

`rasid/` holds the logic and never imports Streamlit. `app/` holds the interface.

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

All are optional. Without them, Rasid quotes the guides and reads reports with rules.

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
- The error rate is faulty cells over all cells: 2.62% for the sample, while 21.1% of its records have a fault. The page shows both.
- The notebook used scripted replies instead of a model. A real model has not been evaluated yet.
- The "supports the answer" check is a heuristic and can miss a negation.
- Without a model, reports are read by known keywords. Anything else goes to human review.

**Next:** name detection, evaluating a real model on reports, and a larger question set.

### Credits

Developed by Layan Alqarni — built during the "Building AI Agent Systems" course at [SDAIA Academy](https://sdaia.gov.sa), under the supervision of trainer أ. لطيفة سعد.

The notebook in `/notebooks` is the original lab reference and is kept unchanged. The [MIT license](LICENSE) covers the code in this repository, not the course material in that notebook. IBM Plex Sans Arabic is bundled under the [SIL Open Font License](app/static/fonts/OFL.txt).
