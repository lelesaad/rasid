<div align="center">

# Rasid

**An Arabic-first agent that gets a dataset ready to publish.<br>It proposes one fix at a time, waits for your approval, and cites the rule behind every decision.**

![Python 3.12](https://img.shields.io/badge/Python-3.12-16493B)
![Streamlit](https://img.shields.io/badge/Streamlit-1.69-A67C2D)
![Works without an API key](https://img.shields.io/badge/API_key-optional-24694F)
![MIT](https://img.shields.io/badge/License-MIT-5C675F)

**[Try the live demo](https://rasid-opendata.streamlit.app)**

<img src="docs/screenshots/03-fix-approval.png" alt="Rasid shows a change before and after and waits for approval, with the readiness report beside the chat" width="860">

</div>

## Contents

- [The problem](#the-problem)
- [What Rasid does](#what-rasid-does)
- [Screenshots](#screenshots)
- [What it checks](#what-it-checks)
- [The publishing rule](#the-publishing-rule)
- [How the agent behaves](#how-the-agent-behaves)
- [Demo mode and model mode](#demo-mode-and-model-mode)
- [Privacy](#privacy)
- [How it works](#how-it-works)
- [Results](#results)
- [Run it locally](#run-it-locally)
- [Deploy it](#deploy-it)
- [Limitations](#limitations)
- [Credits and license](#credits-and-license)

## The problem

Before an open dataset is published, someone has to confirm that it is clean and free of personal data. Done by hand, that review is slow, varies from one reviewer to the next, and is hard to explain later.

## What Rasid does

1. **You upload a CSV**, or open the built-in sample.
2. **Rasid inspects it** and starts the conversation with what it found.
3. **It proposes one fix** and shows the values before and after.
4. **You decide**: approve, skip, or ask for an explanation.
5. **It checks the file again** after each approved change and updates the readiness report beside the chat.
6. **You download** the fixed CSV and the report as an HTML file.

You can also type at any point to ask about a rule, request a specific fix, or describe a problem. The interface is in Arabic, runs right to left, and works on laptops and phones.

<div align="center">
<img src="docs/demo.gif" alt="A full run: inspecting the file, approving fixes, asking about a rule, and reaching the final decision" width="860">
</div>

## Screenshots

| | |
|---|---|
| <img src="docs/screenshots/01-start.png" alt="Start screen" width="420"><br>Start: upload a file or try the sample. | <img src="docs/screenshots/02-agent-opening.png" alt="The agent's first message" width="420"><br>The agent inspects the file and opens the conversation. |
| <img src="docs/screenshots/04-rule-answer.png" alt="An answer citing rule G03.2" width="420"><br>A question about dates, answered with its reference. | <img src="docs/screenshots/05-final-decision.png" alt="The final decision: ready to publish" width="420"><br>The final decision, with both downloads. |
| <img src="docs/screenshots/06-mobile-chat.png" alt="The chat on a phone" width="230"><br>The chat on a phone. | <img src="docs/screenshots/07-mobile-report.png" alt="The report tab on a phone" width="230"><br>The report tab on a phone. |

## What it checks

| Issue | How it is found | What Rasid offers | Rule |
|---|---|---|---|
| Personal data | Saudi mobile numbers and national ID or residency numbers, in Western or Arabic digits | Mask the number | G02.2 |
| Duplicate records | Rows that match an earlier row | Delete the repeated rows | G03.3 |
| Date format | Dates not written as `YYYY-MM-DD` | Convert the clear ones and ask about the rest | G03.2 |
| Name variants | One name spelled in several ways, such as with or without a hamza | Use the most common spelling, or ask if there is a tie | G03.4 |
| Outliers | Percentages outside 0–100, or numbers far from the rest of the column | Ask you: type a value, empty the cell, or leave it | None |
| Missing values | Empty cells and placeholders such as `N/A` | Report only, to be filled in from the source | None |
| Unreadable text | Characters broken by a wrong encoding | Report only | G01.3 |

**Accepted files:** CSV up to 5 MB and 50,000 records, in UTF-8 or Windows-1256, separated by commas, semicolons, tabs or pipes.

## The publishing rule

A file is ready to publish only when both conditions hold:

| Condition | Limit | Rule |
|---|---|---|
| Error rate | 5% or less | G03.1 |
| Personal data | None | G02.2 |

The error rate is **faulty cells ÷ all cells**. Personal data is left out of it because it has its own condition. A duplicate row counts as one faulty cell.

This is plain code in [policy.py](rasid/policy.py), and no language model takes part in it. The data owner still gives the final approval (G01.2).

**The sample file:** 123 records and 9 columns, with 34 findings. Five are personal data. The other 29 are faulty cells out of 1,107, an error rate of **2.62%**. Those faults touch 21.1% of the records, and the report shows both rates. The sample becomes publishable once its personal data is masked; every later fix is an optional improvement.

## How the agent behaves

- **Nothing changes without approval.** It declines "fix everything at once", and you can undo the last step.
- **It does not guess.** `03.09.2026` can be read two ways, so it asks. It flags a 170% completion rate but never suggests a replacement.
- **It shows its work.** Each step lists the tool it ran and the result, such as `mask_personal_data` on 5 cells.
- **It cites its source.** Answers about the rules come from the guides with a reference, and it declines questions they do not cover.
- **It asks when a request is unclear**, and can add the message to the report for human review.
- **It separates "ready to publish" from "could be better"**, so optional improvements never look like blockers.

## Demo mode and model mode

Rasid works fully without a language model. Adding one only changes how it understands what you type.

| | Demo mode | Model mode |
|---|---|---|
| When | No model configured | `BASE_URL` and `MODEL` are set, plus `API_KEY` for a hosted service |
| Understanding messages | Fixed steps and known phrases, **not a language model** | The model picks one tool through function calling; an invalid call is sent back for correction up to twice |
| Answering rule questions | Quotes the rule | The model words the answer; if the citation check rejects it, Rasid quotes the rule instead |
| Who approves changes | You | You. No tool lets the model apply or undo a change |
| If the model fails | Not applicable | Falls back to the demo-mode rules |

Model mode is limited to 20 requests per visit, so a public demo cannot drain an API key.

## Privacy

- **Demo mode sends nothing to a language model.**
- **Model mode never sends rows from your file.** It sends your messages, column names, issue counts and text from the mock guides. When it reads a problem you describe, it also sends today's date.
- **Numbers are removed first.** Mobile and ID numbers are stripped from every message to a hosted model. A model running on your own machine receives messages as typed.
- **Files stay in session memory.** Rasid does not save uploads to disk.

The live demo runs on Streamlit's servers, so do not upload real sensitive data to it.

## How it works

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

**Searching the guides.** Rasid searches by meaning with a multilingual embedding model, and falls back to BM25 keyword search if that model cannot load. When the match is weak but the topic is clear, it reads that topic's rule directly and says so.

**Checking citations.** Each answer is checked on five points: it has a reference, the reference exists, it came from the search results, it is still in force, and its text supports the answer.

**Reading described problems.** A message such as "program P1045 is missing its city" becomes a structured note in the report. The details are validated and corrected up to twice; if they are still invalid, Rasid asks you or offers human review.

### Project structure

```text
app/          Streamlit interface: pages, styling and fonts
rasid/        All the logic; never imports Streamlit
data/         Sample files, mock guides and 40 search questions
notebooks/    The original course notebook, unchanged
scripts/      Generate the mock data and the screenshots
tests/        Automated tests
docs/         Images used in this README
```

### From course lab to product

| Course topic | Where it lives |
|---|---|
| Day 1: cost and latency, prompt tests, retries | [costs.py](rasid/costs.py), [prompts.py](rasid/prompts.py), [llm.py](rasid/llm.py) |
| Day 2: structured output, repair loop, tools, publishing rule | [schema.py](rasid/schema.py), [repair.py](rasid/repair.py), [planner.py](rasid/planner.py), [fixes.py](rasid/fixes.py), [policy.py](rasid/policy.py) |
| Day 3: Arabic normalisation, search, citations | [normalise.py](rasid/normalise.py), [search.py](rasid/search.py), [citations.py](rasid/citations.py) |

The cost and prompt exercises are kept in the code with their tests, but do not appear in the app.

**Built with** Python, Streamlit, pandas, Pydantic, FastEmbed, rank-bm25 and the OpenAI client library.

## Results

**Guide search, measured on 40 questions.** The numbers come from the [course notebook](notebooks/labs_build_agent_system_course.ipynb), and the test suite reproduces them.

| Method | Hit@1 | Hit@5 | MRR | Arabic Hit@1 | English Hit@1 |
|---|---|---|---|---|---|
| **By meaning (default)** | **0.88** | 0.97 | 0.91 | **0.81** | 0.95 |
| Hybrid, improved | 0.47 | 0.78 | 0.58 | 0.52 | 0.42 |
| Hybrid, first version | 0.33 | 0.85 | 0.50 | 0.24 | 0.42 |
| Keywords (BM25) | 0.28 | 0.45 | 0.34 | 0.19 | 0.37 |

Hit@1 is how often the right rule came first, Hit@5 how often it was in the top five, and MRR rewards ranking it higher. Improving the hybrid raised its Hit@1 from 0.33 to 0.47, but searching by meaning alone stayed ahead, so it is the default.

**Repair loop, illustrative only.** In the notebook's example, valid replies rise from 80% to 97%, just short of the 98% target. These counts were not measured on a real model.

## Run it locally

You need Python 3.12 or newer.

```bash
git clone https://github.com/lelesaad/rasid.git
cd rasid
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/main.py
```

The first run downloads the search model (about 240 MB). If that fails, Rasid uses keyword search.

### Add a language model (optional)

Copy the example file and fill in your values:

```bash
cp .env.example .env
```

| Variable | Purpose |
|---|---|
| `BASE_URL` | Any OpenAI-compatible endpoint, or a local Ollama such as `http://127.0.0.1:11434/v1` |
| `API_KEY` | Needed for hosted services only |
| `MODEL` | Model name; it must support function calling |
| `LLM_TIMEOUT` | Seconds per request, 20 by default |

Then load them before starting the app:

```bash
set -a; source .env; set +a
streamlit run app/main.py
```

### Run the tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Deploy it

To run your own copy on Streamlit Community Cloud:

1. Fork this repository.
2. At [share.streamlit.io](https://share.streamlit.io), create an app from your fork with `app/main.py` as the main file.
3. In **Advanced settings**, choose Python 3.12.
4. To use a model, add the variables above under **Secrets**. Never commit them.

Apps sleep after about 12 hours without visitors, and the next visitor has to wake them.

## Limitations

- **Personal data:** it detects Saudi mobile and ID numbers only. It does **not** detect names, emails or addresses, although guide G02.1 counts full names as personal data.
- **Mock content:** guides G01–G04 are mock documents for demonstration, not official ones, and all the data is invented.
- **Model mode:** it has been tested with simulated replies, not yet with a real language model.
- **Demo mode:** it understands common Arabic phrases and asks about anything else.
- **Citation check:** it confirms that an answer matches its source, not that the search found the best rule. It is a heuristic and can miss a negation.

**Next:** detecting names, evaluating a real model, and a larger question set.

## Credits and license

Developed by Layan Alqarni — built during the "Building AI Agent Systems" course at [SDAIA Academy](https://github.com/SDAIAAcademy), under the supervision of trainer أ. لطيفة سعد.

[GitHub](https://github.com/lelesaad) · [LinkedIn](https://www.linkedin.com/in/layan-saad-a3bb59210)

The [MIT license](LICENSE) covers the code in this repository, not the course material in `notebooks/`, which is the original lab reference. IBM Plex Sans Arabic is bundled under the [SIL Open Font License](app/static/fonts/OFL.txt).
