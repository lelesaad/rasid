import json

import streamlit as st

import ui
from rasid.costs import cost, load
from rasid.guides import DATA

ui.page_title("كم يكلّف تشغيل راصد؟", "غيّر الأرقام وشوف أثرها على التكلفة وسرعة الرد. القيم المبدئية من دفتر المختبر.")

inputs, results = st.columns([1, 1.35], gap="large")
with inputs, st.container(key="inputs"):
    requests = st.slider("الطلبات في اليوم", 100, 20_000, 2_000, 100)
    a, b = st.columns(2)
    tokens_in = a.number_input("الرموز الداخلة", 1, 100_000, 299, 50, help="متوسط رموز (tokens) الطلب الواحد")
    tokens_out = b.number_input("الرموز الخارجة", 1, 50_000, 250, 50, help="متوسط رموز (tokens) الرد الواحد")
    days = st.slider("أيام العمل في الشهر", 1, 31, 20)
    st.html('<p class="field-label">السعر لكل مليون رمز، بالدولار</p>')
    a, b = st.columns(2)
    small_in = a.number_input("نموذج صغير، داخل", 0.0, 1000.0, 0.10, 0.05)
    small_out = b.number_input("نموذج صغير، خارج", 0.0, 1000.0, 0.40, 0.05)
    a, b = st.columns(2)
    large_in = a.number_input("نموذج كبير، داخل", 0.0, 1000.0, 3.00, 0.50)
    large_out = b.number_input("نموذج كبير، خارج", 0.0, 1000.0, 15.00, 0.50)

small = cost(requests, tokens_in, tokens_out, small_in, small_out, days)
large = cost(requests, tokens_in, tokens_out, large_in, large_out, days)
with results:
    with st.container(key="cost_result"):
        st.html(f'<h2>التكلفة الشهرية</h2><div class="money"><div><span>نموذج صغير</span><strong>{ui.num(f"${small.monthly:,.2f}")}</strong></div>'
                f'<div><span>نموذج كبير</span><strong>{ui.num(f"${large.monthly:,.2f}")}</strong></div></div>'
                + ui.bars([("صغير", small.monthly, f"${small.monthly:,.0f}"), ("كبير", large.monthly, f"${large.monthly:,.0f}")],
                          max(small.monthly, large.monthly)))
        ui.table(["", "في اليوم", "لكل ألف طلب"],
                 [["نموذج صغير", ui.num(f"${small.daily:,.2f}"), ui.num(f"${small.per_thousand:,.3f}")],
                  ["نموذج كبير", ui.num(f"${large.daily:,.2f}"), ui.num(f"${large.per_thousand:,.3f}")]], "تفاصيل التكلفة")

ui.section("كم ينتظر المستخدم؟", "زمن أول كلمة، ثم زمن كتابة بقية الرد.")
inputs, results = st.columns([1, 1.35], gap="large")
with inputs, st.container(key="inputs2"):
    ttft = st.slider("زمن أول كلمة، بالثواني", 0.1, 5.0, 0.8, 0.1)
    speed = st.slider("سرعة الكتابة، رمز في الثانية", 5, 300, 70, 5)
    peak = st.slider("حصة ساعة الذروة من طلبات اليوم %", 5, 100, 20, 5)
timing = load(requests, tokens_out, ttft, speed, peak)
with results:
    first = ttft / timing.latency * 100
    st.html(
        f'<div class="latency"><strong>{ui.num(f"{timing.latency:.2f}")}<span> ثانية للرد الكامل</span></strong>'
        f'<div class="stack" role="img" aria-label="أول كلمة {ttft:.1f} ثانية والكتابة {timing.writing_time:.2f} ثانية">'
        f'<i class="b" style="width:{first:.1f}%" title="أول كلمة: {ttft:.1f} ثانية"></i><i class="a" style="width:{100 - first:.1f}%" title="الكتابة: {timing.writing_time:.2f} ثانية"></i></div>'
        f'<div class="legend"><span class="b">أول كلمة {ui.num(f"{ttft:.1f}")} ث</span><span class="a">الكتابة {ui.num(f"{timing.writing_time:.2f}")} ث</span></div>'
        f'<p>في ساعة الذروة يصل {ui.num(f"{timing.peak_requests:,.0f}")} طلب، أي {ui.num(f"{timing.requests_per_second:.2f}")} طلب في الثانية.</p></div>')

ui.section("العربية ليست أغلى دائمًا", "عدد الرموز للطلب نفسه يختلف حسب النموذج. القياس من دفتر المختبر.")
tokens = json.loads((DATA / "notebook_results.json").read_text(encoding="utf-8"))["tokens"]
examples = {"Arabic": ("عربي", "افحص جودة ملف البرامج التدريبية"), "English": ("إنجليزي", "Check the quality of the training programs file"),
            "Arabizi": ("عربيزي", "ef7as jawdat malaf al baramej al tadreebiya"), "Mixed": ("مختلط", "افحص الـ data quality لملف البرامج")}
ui.table(["اللغة", "الطلب", "ALLaM-7B", "Qwen3-0.6B"],
         [[examples[k][0], f"<bdi>{examples[k][1]}</bdi>", ui.num(v["ALLaM-7B"]), ui.num(v["Qwen3-0.6B"])] for k, v in tokens.items()],
         "عدد الرموز حسب اللغة والنموذج", wide=True)
