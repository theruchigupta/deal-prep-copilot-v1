# Deal Prep Copilot (v1)

A prototype that prepares a corporate banker for a meeting with a client CFO. It brings together five source documents — quarterly results, the credit agreement, an earnings-call excerpt, CRM notes and payments activity — and produces a meeting brief, grounded answers to follow-up questions, and a client-safe follow-up email.

**Why it exists:** a summary is easy. But when a banker sits with a CFO, the numbers run into billions, and a single wrong digit can cost a relationship worth millions. So v1 is built around trust:

- **Every fact is cited** — shown beside the exact source sentence it came from, matched in code.
- **Every calculation is checked in code** — not left to the model — with its inputs shown.
- **Internal stays internal** — the client email never uses internal credit terms, payments data or CRM notes.
- **Nothing is sent or moved automatically** — the banker reviews everything.
- **10 automated evaluations** test accuracy, abstaining when data is missing, privacy and refusals.

All data is **fictional**: a banker at Harbor & Pine Capital preparing to meet Dana Ortiz, CFO of Northwind Freight Co.

Designed and built by Ruchi Gupta with OpenAI Codex; pressure-tested with Google Antigravity.

## Two ways to run it

| App | What it does | Needs an API key? |
|---|---|---|
| `demo_app.py` | Public preview with prewritten, source-checked outputs | No — free to run |
| `app.py` | Live version: generates briefs, answers open questions, runs the evaluations | Yes (OpenAI) |

### Run the preview

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run demo_app.py
```

### Run the live version

Add your own key to `.streamlit/secrets.toml` (this file is ignored by Git — never commit it):

```toml
OPENAI_API_KEY = "your-key-here"
```

Then run `streamlit run app.py`. Each evaluation run can make up to eight API requests.

## Files

- `demo_app.py` — no-API preview
- `app.py` — live app with citation matching, code-checked calculations and evaluations
- `SPEC.md` — product spec
- `data/` — five fictional source documents
- `evals/eval_questions.json` — ten evaluation questions and their pass/fail rules
- `screenshots/` — screens from the demo

## What's next (v2)

A cleaner interface, banker corrections turned into new tests, model-graded evaluations, and drafting the CRM call report right after the meeting.
