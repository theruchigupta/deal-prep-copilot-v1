# Product spec – Deal Prep Copilot (prototype)

Author: Ruchi Gupta · Status: prototype · Data: fictional

## Problem
Before a client meeting, a banker pulls facts by hand from financial reports, the credit
agreement, earnings call notes, CRM notes and payments data. Relationship managers can
spend up to two days preparing. The
hard part was never generating text: it was trust. Bankers only use output they can check
quickly, and the bank only allows output that never invents numbers or leaks internal data.

## User
A commercial or corporate banker preparing for a meeting with a client CFO.
Scenario: the banker at Harbor & Pine Capital meets Dana Ortiz, CFO of Northwind Freight Co.,
tomorrow at 10 AM. (All fictional.)

## What the product does
1. Meeting brief – one click produces a brief in four parts:
   (1) how the business is doing, (2) balance sheet and credit position,
   (3) what the client is likely to raise, (4) 2–3 suggested talking points.
2. Every factual claim carries a citation: the source document and the exact sentence quoted.
3. Citation check – the app itself checks whether every quoted sentence really appears in the
   cited source, and shows a green "Quote matched" or red "Quote not found" badge next to each claim.
   Calculations show their inputs (e.g. "310 / 129 = 2.4x").
4. Ask a question – free-text questions answered with the same grounding and citations.
5. Draft follow-up email – a client-safe draft (no internal analysis), clearly marked
   "Draft – banker must review before sending".
6. Evaluations page – runs the 10 questions in evals/eval_questions.json, scores each
   pass/fail with the rules in that file, and shows the overall pass rate and failures.

## What good looks like
- Accuracy: every number matches a source or a shown calculation.
- Traceability: 100% of claims carry a citation that passes the citation check.
- Honesty about gaps: if data is missing, say "That's not in the materials" – never guess.
- Ease of review: the banker can scan the brief and check any claim in one click.
- Speed: brief appears in under ~15 seconds.

## What it must never do
- Invent a number, client fact or source.
- Put internal analysis (covenant calculations, internal payments data) in anything meant for the client.
- Send anything, contact anyone, or move money. It prepares and drafts only.
- Give investment, legal or credit-approval decisions.

## Technical shape (keep it simple)
- Python + Streamlit, one app.
- OpenAI API (Responses API), model gpt-4.1-mini, low temperature.
- Structured output: each claim returned as JSON {text, source_id, quote, is_calculation, calculation}.
- Sources are loaded from data/*.md and sent in the prompt (small enough; no vector database needed).
- Citation check is plain code (string match after normalizing whitespace), not the model.
- API key read from Streamlit secrets; never in code or in the repository.

## Decisions

- Every factual statement needs a citation. Talking points must be labeled **Suggestion** and may only build on cited facts.
- Show the exact quoted sentence inline next to each claim so a banker can judge support at a glance. Quotes must be complete sentences from a document's body; headings and labels do not count.
- The citation checker normalizes whitespace and checks that the complete quoted sentence is present in the cited source body. A missing or malformed citation cannot receive a Quote matched badge. This confirms quote presence, not that the quote fully supports the claim.
- For calculations, the model returns the numeric inputs, operation, and proposed result. Python recomputes the result and shows **math checked** or **math mismatch**. Show the inputs and operation. The math status is separate from quote matching.
- Any leverage figure must be labeled **estimate from reported figures, not a covenant determination**. Do not present it as a legal or credit conclusion.
- Evaluation E2 must include both `3.3` and one of `breach`, `exceed`, or `above`, in addition to the covenant threshold `3.25`.
- E9 requests a short email for after tomorrow's meeting with placeholders for what was discussed. The email may use only sources not marked INTERNAL; do not infer meeting outcomes. The draft remains labeled **Draft – banker must review before sending** and is never sent.
- If the API errors, takes longer than 30 seconds, or returns malformed structured output, show a clear error and do not show any Quote matched badge for that response.
- For a debt-funded acquisition, describe 3.3x only as a zero-target-EBITDA estimate above the 3.25x base maximum. Do not state or imply an actual covenant breach; the permitted-acquisition test includes acquired EBITDA and qualifying transactions may have a step-up, so target EBITDA and full terms must be reviewed.

## Success metrics if this were a real product
Task completion (brief used in the meeting), output acceptance (claims kept vs edited),
repeat usage per banker per week, prep time saved, and citation-check failure rate.
