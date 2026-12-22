"""Generate the mock CSV files. Everything here is invented.

The faulty file matches the totals quoted in the notebook: 123 records, 34 issues,
5 of them personal data, 7 dates, 5 name variants. Mobile numbers are obvious
placeholders and the ID numbers fail the official checksum, so none can be real.
"""

import csv
import random
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
COLUMNS = ["program_id", "program_name", "provider", "city", "field",
           "start_date", "enrolled", "completion_rate", "contact"]
PROVIDERS = ["أكاديمية المهارات الرقمية", "معهد الإدارة الحديثة",
             "مركز التقنية المتقدمة", "منصة تعلّم المفتوحة"]
CITIES = ["الرياض", "جدة", "الدمام", "أبها", "المدينة المنورة"]
TOPICS = {
    "تحليل البيانات": ["أساسيات تحليل البيانات", "تصوير البيانات", "الإحصاء التطبيقي", "قواعد البيانات"],
    "الذكاء الاصطناعي": ["مقدمة في الذكاء الاصطناعي", "تعلم الآلة", "معالجة اللغة العربية", "بناء الوكلاء"],
    "الأمن السيبراني": ["أمن الشبكات", "حماية التطبيقات", "الاستجابة للحوادث", "التوعية الأمنية"],
    "إدارة المشاريع": ["إدارة المشاريع الرشيقة", "تخطيط المشاريع", "إدارة المخاطر", "قيادة الفرق"],
}


def clean_rows() -> list[dict]:
    rng = random.Random(1023)
    rows = []
    for n in range(119):
        area = rng.choice(list(TOPICS))
        rows.append({
            "program_id": f"P{1001 + n}",
            "program_name": f"{rng.choice(TOPICS[area])} - الدفعة {n + 1}",
            "provider": rng.choice(PROVIDERS),
            "city": rng.choice(CITIES),
            "field": area,
            "start_date": f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
            "enrolled": rng.randint(40, 260),
            "completion_rate": rng.randint(58, 97),
            "contact": f"programs{rng.randint(1, 4)}@example.org",
        })
    return rows


def inject_errors(rows: list[dict]) -> list[dict]:
    at = {r["program_id"]: r for r in rows}

    # 7 dates
    for pid, value in {"P1021": "14/03/2026", "P1023": "22-12-2026", "P1037": "2026/05/09",
                       "P1052": "٢٠٢٦-٠٦-١٥", "P1066": "7 أبريل 2026", "P1084": "03.09.2026",
                       "P1111": "2026-13-05"}.items():
        at[pid]["start_date"] = value
    # 5 spellings of provider names
    for pid, value in {"P1015": "اكاديمية المهارات الرقمية", "P1021": "أكاديمـــية المهارات الرقمية",
                       "P1048": "معهد الاداره الحديثه", "P1073": "مركز التقنيه المتقدمه",
                       "P1096": "منصة تعلم المفتوحة"}.items():
        at[pid]["provider"] = value
    # 5 personal data
    for pid, value in {"P1033": "0500000001", "P1078": "+966 50 000 0002", "P1059": "٠٥٠٠٠٠٠٠٠٣",
                       "P1090": "0500000004", "P1105": "1000000001"}.items():
        at[pid]["contact"] = value
    # 8 missing
    for pid, column in [("P1045", "city"), ("P1021", "enrolled"), ("P1009", "city"), ("P1030", "field"),
                        ("P1057", "contact"), ("P1070", "completion_rate"), ("P1088", "enrolled"),
                        ("P1114", "program_name")]:
        at[pid][column] = ""
    # 5 outliers
    for pid, column, value in [("P1009", "completion_rate", 170), ("P1041", "completion_rate", -12),
                               ("P1062", "completion_rate", 890), ("P1019", "enrolled", 18500),
                               ("P1099", "enrolled", 9400)]:
        at[pid][column] = value
    # 4 duplicates
    out = []
    for row in rows:
        out.append(row)
        if row["program_id"] in {"P1012", "P1050", "P1081", "P1102"}:
            out.append(dict(row))
    return out


def write(name: str, rows: list[dict]) -> None:
    with open(DATA / name, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    write("training_programs_clean.csv", clean_rows())
    write("training_programs.csv", inject_errors(clean_rows()))
