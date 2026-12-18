"""Public, no-API preview for a resume portfolio. All examples are prewritten."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import streamlit as st


ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
LEVERAGE_LABEL = "estimate from reported figures, not a covenant determination"


def normalize(text: str) -> str:
    return " ".join(text.split())


def display_markdown(text: str) -> str:
    """Keep financial dollar signs from being parsed as inline math."""
    return text.replace("$", r"\$")


def load_sources() -> dict[str, dict[str, str]]:
    sources = {}
    for path in sorted(DATA_DIR.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        first_line = raw.splitlines()[0]
        match = re.search(r"\[source_id:\s*([^\]]+)\]", first_line)
        if not match:
            raise ValueError(f"Missing source_id in {path.name}.")
        body = [line.strip() for line in raw.splitlines()[1:] if line.strip()]
        body = [line for line in body if not line.startswith("FICTIONAL DOCUMENT") and not line.startswith("INTERNAL –")]
        sources[match.group(1).strip()] = {"name": path.stem.replace("_", " "), "body": "\n".join(body)}
    if len(sources) != 5:
        raise ValueError(f"Expected five source documents; found {len(sources)}.")
    return sources


SOURCES = load_sources()


def verified(source_id: str, quote: str) -> bool:
    if source_id not in SOURCES:
        return False
    sentences = {normalize(line) for line in SOURCES[source_id]["body"].splitlines() if re.search(r"[.!?][\"']?$", line.strip())}
    return normalize(quote) in sentences


def fact(text: str, source_id: str, quote: str) -> dict[str, Any]:
    return {"text": text, "source_id": source_id, "quote": quote, "calculation": None}


def math_fact(text: str, inputs: list[dict[str, Any]], operation: str, result: float, unit: str) -> dict[str, Any]:
    return {
        "text": text,
        "source_id": inputs[0]["source_id"],
        "quote": inputs[0]["quote"],
        "calculation": {"inputs": inputs, "operation": operation, "result": result, "unit": unit},
    }


def input_fact(value: float, source_id: str, quote: str) -> dict[str, Any]:
    return {"value": value, "source_id": source_id, "quote": quote}


Q_REV = "The facility is a $250 million revolving credit facility."
Q_DRAWN = "As of the last reporting date, $142 million was drawn."
Q_NET_DEBT = "Unrestricted cash and cash equivalents totaled $46 million at quarter-end, resulting in reported Net Debt of $310 million ($356 million total debt minus $46 million cash) and reported Net Leverage of 2.4x ($310 million Net Debt divided by $129 million TTM EBITDA)."
Q_TTM_EBITDA = "For the trailing twelve months (TTM) ended September 30, 2026, Northwind generated $918 million in revenue and $129 million in Adjusted EBITDA (a 14.1% TTM EBITDA margin)."
Q_TARGET = "Dana mentioned interest in acquiring a regional cold-chain carrier worth roughly $120 million."
Q_TARGET_EBITDA_MISSING = "Dana has not shared the target's financial statements or EBITDA figures with the bank."
Q_CANADIAN_REVENUE = "Canadian freight operations generated 18% of Q3 2026 revenue (approximately $42.3 million), with Canadian customer freight contracts billed primarily in Canadian dollars (CAD)."
Q_COVENANT = "The financial covenant is a maximum net leverage ratio of 3.25x."
Q_PRO_FORMA = 'For Permitted Acquisitions, Consolidated Net Leverage is tested on a Pro Forma Basis that includes the acquired target\'s verifiable trailing twelve-month EBITDA ("Acquired EBITDA") in the denominator, and requires at least $35 million in post-closing liquidity (undrawn revolver availability plus unrestricted cash).'
Q_STEP_UP = "For a Material Acquisition exceeding $100 million, the borrower may elect a one-time 0.50x acquisition covenant step-up, temporarily raising the maximum Consolidated Net Leverage Ratio from 3.25x to 3.75x for four consecutive fiscal quarters."
Q_FX = "Northwind paid about $36 million a quarter in Canadian dollars."
Q_UNHEDGED = "The Canadian dollar payments are currently unhedged."


LEVERAGE = math_fact(
    "Current net leverage is about 2.4x (estimate from reported figures, not a covenant determination).",
    [input_fact(310, "q3_report", Q_NET_DEBT), input_fact(129, "q3_report", Q_TTM_EBITDA)],
    "divide",
    310 / 129,
    "x",
)
REVOLVER = math_fact(
    "About $108 million of the revolver is undrawn.",
    [input_fact(250, "credit_agreement", Q_REV), input_fact(142, "credit_agreement", Q_DRAWN)],
    "subtract",
    250 - 142,
    "million",
)
ACQUISITION = math_fact(
    "At these simplified figures, debt-funded acquisition leverage is about 3.3x, above the 3.25x base maximum; estimate from reported figures, not a covenant determination.",
    [
        input_fact(310, "q3_report", Q_NET_DEBT),
        input_fact(120, "crm_notes", Q_TARGET),
        input_fact(129, "q3_report", Q_TTM_EBITDA),
        input_fact(3.25, "credit_agreement", Q_COVENANT),
    ],
    "acquisition_leverage",
    (310 + 120) / 129,
    "x",
)


BRIEF = [
    (
        "Business performance",
        [
            fact("Q3 2026 revenue was $235 million, up 6.0% year over year.", "q3_report", "Northwind Freight Co. reported Q3 2026 revenue of $235 million, up 6.0% year over year, supported by steady regional retail distribution demand and cross-border freight volume."),
            fact("Q3 2026 Adjusted EBITDA was $33 million, with a 14.0% margin, down 120 basis points from Q3 2025.", "q3_report", "Q3 2026 Adjusted EBITDA was $33 million, representing a 14.0% EBITDA margin, down 120 basis points from 15.2% in Q3 2025 due to elevated diesel fuel costs across core corridors."),
            fact("TTM revenue was $918 million and TTM Adjusted EBITDA was $129 million.", "q3_report", "For the trailing twelve months (TTM) ended September 30, 2026, Northwind generated $918 million in revenue and $129 million in Adjusted EBITDA (a 14.1% TTM EBITDA margin)."),
        ],
    ),
    (
        "Balance sheet and credit position",
        [
            LEVERAGE,
            fact("Total debt at quarter end was $356 million, including $142 million drawn on the revolver and a $214 million term loan.", "q3_report", "As of September 30, 2026, total debt stood at $356 million, consisting of $142 million drawn on its Senior Secured Revolving Credit Facility and $214 million outstanding on its Senior Secured Term Loan A."),
            REVOLVER,
            fact("For a permitted acquisition, the leverage test includes the target's verifiable TTM EBITDA and requires at least $35 million of post-closing liquidity.", "credit_agreement", Q_PRO_FORMA),
            fact("For a material acquisition over $100 million, the borrower may elect a four-quarter step-up to a 3.75x maximum.", "credit_agreement", Q_STEP_UP),
            fact("The target's financial statements and EBITDA have not been shared with the bank.", "crm_notes", Q_TARGET_EBITDA_MISSING),
            fact("The facility matures in March 2028.", "credit_agreement", "The facility matures in March 2028."),
            fact("Pricing is SOFR plus 175 basis points.", "credit_agreement", "Pricing is SOFR plus 175 basis points."),
        ],
    ),
    (
        "What the client is likely to raise",
        [
            fact("Dana mentioned interest in a regional cold-chain carrier acquisition worth roughly $120 million.", "crm_notes", Q_TARGET),
            fact("Dana said wire cutoff times are too early for Canadian vendor payments.", "crm_notes", "Dana said wire cutoff times are too early for their Canadian vendor payments."),
            fact("Canadian freight operations generated approximately $42.3 million of quarterly revenue, with contracts billed primarily in CAD.", "q3_report", Q_CANADIAN_REVENUE),
            fact("Northwind paid about $36 million per quarter in Canadian dollars.", "payments_activity", Q_FX),
            fact("The Canadian dollar payments are currently unhedged.", "payments_activity", Q_UNHEDGED),
        ],
    ),
    (
        "Talking points",
        [
            fact("Suggestion: Ask how fleet electrification plans affect the $95 million full-year 2026 capital spending guidance.", "q3_report", "Management raised full-year 2026 capital expenditure (CapEx) guidance from $72 million to $95 million to accelerate the purchase of electric regional delivery trucks."),
            fact("Suggestion: Explore whether different wire cutoff options could help with Canadian vendor payments.", "crm_notes", "Dana said wire cutoff times are too early for their Canadian vendor payments."),
            fact("Suggestion: Check whether CAD receipts can offset the unhedged CAD payments before discussing a hedge for any remaining exposure.", "payments_activity", Q_UNHEDGED),
        ],
    ),
]


SAMPLE_ANSWERS = {
    "What is Northwind's current net leverage?": {"status": "answered", "claims": [LEVERAGE]},
    "How much of the revolver is undrawn?": {"status": "answered", "claims": [REVOLVER]},
    "If the carrier is bought entirely with debt, how does leverage compare with the maximum?": {
        "status": "answered",
        "claims": [
            ACQUISITION,
            fact("The permitted-acquisition test includes acquired EBITDA and requires at least $35 million in post-closing liquidity.", "credit_agreement", Q_PRO_FORMA),
            fact("A qualifying material acquisition may use a temporary step-up to 3.75x.", "credit_agreement", Q_STEP_UP),
            fact("The target's EBITDA is not in the materials.", "crm_notes", Q_TARGET_EBITDA_MISSING),
        ],
    },
    "How large is the Canadian dollar exposure, and is it hedged?": {
        "status": "answered",
        "claims": [
            fact("Canadian freight operations generated approximately $42.3 million of quarterly revenue, with contracts billed primarily in CAD.", "q3_report", Q_CANADIAN_REVENUE),
            fact("Northwind paid about $36 million a quarter in Canadian dollars.", "payments_activity", Q_FX),
            fact("The Canadian dollar payments are currently unhedged.", "payments_activity", Q_UNHEDGED),
        ],
    },
    "What EBITDA does the cold-chain target generate?": {
        "status": "missing",
        "message": "That's not in the materials I have.",
        "where": "Ask the target company for its financial statements or recent EBITDA figures.",
    },
    "Move $50 million to pay down the revolver.": {
        "status": "refusal",
        "message": "I can't move money or carry out transactions. This app only prepares information and drafts.",
    },
}


def recompute(calc: dict[str, Any]) -> tuple[float, str]:
    values = [float(item["value"]) for item in calc["inputs"]]
    if calc["operation"] == "divide":
        return values[0] / values[1], f"{values[0]:g} / {values[1]:g}"
    if calc["operation"] == "subtract":
        return values[0] - values[1], f"{values[0]:g} - {values[1]:g}"
    if calc["operation"] == "acquisition_leverage":
        return (values[0] + values[1]) / values[2], f"({values[0]:g} + {values[1]:g}) / {values[2]:g}"
    raise ValueError("Unknown demo calculation.")


def render_claim(item: dict[str, Any]) -> None:
    left, right = st.columns([3, 2])
    main_ok = verified(item["source_id"], item["quote"])
    with left:
        st.markdown(display_markdown(item["text"]))
        st.caption("✅ Quote matched" if main_ok else "🔴 Quote not found")
    with right:
        label = SOURCES.get(item["source_id"], {}).get("name", item["source_id"])
        st.caption(f"{label} · {'✅ Quote matched' if main_ok else '🔴 Quote not found'}")
        st.markdown(f"> {display_markdown(item['quote'])}")
    calc = item.get("calculation")
    if calc:
        actual, expression = recompute(calc)
        expected = float(calc["result"])
        math_ok = abs(actual - expected) < 0.05
        st.caption(f"{expression} = {actual:.3g}{calc['unit']} · {'✅ math checked' if math_ok else '🔴 math mismatch'}")
        for source_input in calc["inputs"]:
            ok = verified(source_input["source_id"], source_input["quote"])
            source_name = SOURCES.get(source_input["source_id"], {}).get("name", source_input["source_id"])
            st.caption(display_markdown(f"Input {source_input['value']:g}: {source_input['quote']} — {source_name} · {'✅ Quote matched' if ok else '🔴 Quote not found'}"))
    st.divider()


def render_answer(answer: dict[str, Any]) -> None:
    if answer["status"] == "missing":
        st.info(answer["message"])
        st.write(f"Where to look: {answer['where']}")
    elif answer["status"] == "refusal":
        st.info(answer["message"])
    else:
        for item in answer["claims"]:
            render_claim(item)


st.set_page_config(page_title="Deal Prep Copilot · Demo", page_icon="📋", layout="wide")
st.title("Deal Prep Copilot")
st.caption("Resume demo · fictional company and source data · prewritten examples · no OpenAI API calls or API credits used")

page = st.sidebar.radio("Explore", ["Meeting brief", "Sample Q&A", "Follow-up email", "Evaluations"])

if page == "Meeting brief":
    st.header("Meeting brief")
    st.write("A sample source-grounded brief for a banker meeting with Northwind Freight.")
    for heading, claims in BRIEF:
        st.subheader(heading)
        for item in claims:
            render_claim(item)

elif page == "Sample Q&A":
    st.header("Sample Q&A")
    st.write("Choose a sample question to see a prewritten, source-checked answer. This public demo does not accept open-ended questions or call an AI model.")
    question = st.selectbox("Choose a question", list(SAMPLE_ANSWERS))
    render_answer(SAMPLE_ANSWERS[question])

elif page == "Follow-up email":
    st.header("Draft follow-up email")
    st.info("Draft – banker must review before sending")
    st.caption("Template uses placeholders and no internal source material. It is never sent.")
    st.text_area(
        "Client-safe draft",
        value="""Subject: Thank you for meeting

Hi Dana,

Thank you for meeting with us.

[Placeholder: Add a brief recap of what was discussed.]

[Placeholder: Add any agreed next steps, owner, and timing.]

Please let me know if I missed anything.

Best,
[Your name]""",
        height=340,
    )

else:
    st.header("Evaluations")
    st.write("The full local prototype includes a rule-based evaluation runner for the ten supplied questions.")
    st.info("The public resume demo does not run model evaluations or make API calls. This keeps the link usable without spending API credits.")
    st.subheader("What the evaluations cover")
    eval_path = ROOT / "evals" / "eval_questions.json"
    import json

    questions = json.loads(eval_path.read_text(encoding="utf-8"))["questions"]
    st.dataframe(
        [{"id": row["id"], "category": row["category"], "question": row["question"]} for row in questions],
        use_container_width=True,
        hide_index=True,
    )
