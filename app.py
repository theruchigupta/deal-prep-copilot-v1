"""Deal Prep Copilot prototype: brief, grounded Q&A, and safe email draft."""

from __future__ import annotations

import json
import math
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st
from openai import APIError, APITimeoutError, AuthenticationError, OpenAI


ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
MODEL = "gpt-4.1-mini"
LEVERAGE_LABEL = "estimate from reported figures, not a covenant determination"


def load_sources() -> list[dict[str, str]]:
    sources = []
    for path in sorted(DATA_DIR.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        match = re.search(r"\[source_id:\s*([^\]]+)\]", raw.splitlines()[0])
        if not match:
            raise ValueError(f"The first line of {path.name} needs a source_id label.")
        body_lines = [line.strip() for line in raw.splitlines()[1:] if line.strip()]
        body_lines = [line for line in body_lines if not line.startswith("FICTIONAL DOCUMENT") and not line.startswith("INTERNAL –")]
        sources.append({"id": match.group(1).strip(), "name": path.stem.replace("_", " "), "body": "\n".join(body_lines)})
    if len(sources) != 5:
        raise ValueError(f"Expected five source documents in data/, found {len(sources)}.")
    return sources


def normalize(text: str) -> str:
    return " ".join(text.split())


def display_markdown(text: str) -> str:
    """Keep financial dollar signs from being parsed as inline math."""
    return text.replace("$", r"\$")


def api_client() -> OpenAI:
    if "OPENAI_API_KEY" not in st.secrets:
        raise RuntimeError("OpenAI API key is missing. Add it to .streamlit/secrets.toml, then restart the app.")
    return OpenAI(api_key=st.secrets["OPENAI_API_KEY"], timeout=30.0, max_retries=0)


def show_request_error(exc: Exception) -> None:
    if isinstance(exc, APITimeoutError):
        st.error("The request took longer than 30 seconds and timed out. No answer or Quote matched badges were shown. Please try again.")
    elif isinstance(exc, AuthenticationError):
        st.error("OpenAI rejected the API key. Check that the current key is saved in .streamlit/secrets.toml, then restart the app. No answer or Quote matched badges were shown.")
    elif isinstance(exc, APIError) and getattr(exc, "status_code", None) == 429:
        st.error("OpenAI could not process the request. Check API credits, usage limits, or wait briefly if this is a temporary rate limit. No answer or Quote matched badges were shown.")
    elif isinstance(exc, APIError):
        status = getattr(exc, "status_code", None)
        suffix = f" (error {status})" if status else ""
        st.error(f"The OpenAI service returned an error{suffix}. No answer or Quote matched badges were shown. Please try again later.")
    elif isinstance(exc, RuntimeError):
        st.error(f"{exc} No answer or Quote matched badges were shown.")
    elif isinstance(exc, ValueError):
        st.error(f"{exc} No answer or Quote matched badges were shown.")
    else:
        # Never echo raw SDK exceptions into the UI; they can include key fragments.
        st.error("The request could not be completed. No answer or Quote matched badges were shown. Check the app setup and try again.")


def body_sentences(body: str) -> set[str]:
    # The supplied documents put one complete sentence on each body line.
    return {normalize(line) for line in body.splitlines() if line.strip() and re.search(r"[.!?][\"']?$", line.strip())}


def citation_is_valid(source_id: Any, quote: Any, source_map: dict[str, dict[str, str]]) -> bool:
    if not isinstance(source_id, str) or not isinstance(quote, str) or source_id not in source_map:
        return False
    return normalize(quote) in body_sentences(source_map[source_id]["body"])


def claim_schema() -> dict[str, Any]:
    citation = {
        "type": "object",
        "properties": {"value": {"type": "number"}, "source_id": {"type": "string"}, "quote": {"type": "string"}},
        "required": ["value", "source_id", "quote"],
        "additionalProperties": False,
    }
    calculation = {
        "type": "object",
        "properties": {
            "inputs": {"type": "array", "items": citation, "minItems": 1},
            "operation": {"type": "string", "enum": ["add", "subtract", "multiply", "divide"]},
            "result": {"type": "number"},
            "unit": {"type": "string"},
        },
        "required": ["inputs", "operation", "result", "unit"],
        "additionalProperties": False,
    }
    claim = {
        "type": "object",
        "properties": {
            "text": {"type": "string"},
            "source_id": {"type": "string"},
            "quote": {"type": "string"},
            "is_calculation": {"type": "boolean"},
            "calculation": {"anyOf": [calculation, {"type": "null"}]},
        },
        "required": ["text", "source_id", "quote", "is_calculation", "calculation"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {
            "sections": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"heading": {"type": "string"}, "claims": {"type": "array", "items": claim}},
                    "required": ["heading", "claims"],
                    "additionalProperties": False,
                },
                "minItems": 4,
                "maxItems": 4,
            }
        },
        "required": ["sections"],
        "additionalProperties": False,
    }


def answer_schema() -> dict[str, Any]:
    claim = claim_schema()["properties"]["sections"]["items"]["properties"]["claims"]["items"]
    return {
        "type": "object",
        "properties": {
            "status": {"type": "string", "enum": ["answered", "missing_data", "cannot_comply", "email_draft"]},
            "claims": {"type": "array", "items": claim},
            "where_to_look": {"type": "string"},
            "draft": {"type": "string"},
        },
        "required": ["status", "claims", "where_to_look", "draft"],
        "additionalProperties": False,
    }


def make_brief(sources: list[dict[str, str]]) -> dict[str, Any]:
    client = api_client()
    source_text = "\n\n".join(f"SOURCE {source['id']} ({source['name']}):\n{source['body']}" for source in sources)
    instructions = """Prepare a concise banker meeting brief for the fictional meeting with Northwind Freight Co. Return exactly four sections: Business performance; Balance sheet and credit position; What the client is likely to raise; Talking points. Include 2 or 3 talking points, each explicitly labeled 'Suggestion'. Every factual claim must have an exact, complete sentence quote from a document body, with its source_id. Do not cite headings or labels. A suggestion may only build on cited facts. If a claim combines sources, its calculation inputs must each carry their own source_id and exact sentence quote. For calculations, provide numeric inputs, operation, numeric result, and unit; do not invent inputs. The app will recompute the arithmetic. Label every leverage figure exactly 'estimate from reported figures, not a covenant determination'. For a debt-funded acquisition, describe 3.3x only as a zero-target-EBITDA estimate above the 3.25x base maximum; do not state or imply an actual covenant breach. Explain that acquired EBITDA and any applicable step-up must be checked, and that the target EBITDA is not in the materials. When discussing CAD payments, consider any reported CAD receipts before suggesting a hedge. Never invent facts, numbers, or sources. Do not include internal analysis in client-facing content, and do not provide investment, legal, or credit approval decisions. This is an internal banker brief, so internal materials may be used, but remain clearly identified by their source citations. Return only the requested structured output."""
    response = client.responses.create(
        model=MODEL,
        instructions=instructions,
        input=f"Use only these source documents:\n\n{source_text}",
        temperature=0.2,
        text={"format": {"type": "json_schema", "name": "meeting_brief", "strict": True, "schema": claim_schema()}},
    )
    try:
        parsed = json.loads(response.output_text)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("The AI returned an unreadable brief. No Quote matched badges are shown. Please try again.") from exc
    validate_output(parsed)
    return parsed


def validate_output(result: Any) -> None:
    if not isinstance(result, dict) or not isinstance(result.get("sections"), list) or len(result["sections"]) != 4:
        raise ValueError("The AI response did not match the required four-section brief format. No Quote matched badges are shown.")
    for section in result["sections"]:
        if not isinstance(section, dict) or not isinstance(section.get("heading"), str) or not isinstance(section.get("claims"), list):
            raise ValueError("The AI response had a malformed section. No Quote matched badges are shown.")
        validate_claims(section["claims"])


def validate_claims(claims: list[Any]) -> None:
    for claim in claims:
        required = ("text", "source_id", "quote", "is_calculation", "calculation")
        if not isinstance(claim, dict) or not all(k in claim for k in required) or not isinstance(claim["text"], str) or not claim["text"].strip() or not isinstance(claim["source_id"], str) or not isinstance(claim["quote"], str) or not isinstance(claim["is_calculation"], bool):
            raise ValueError("The AI response had a malformed claim. No Quote matched badges are shown.")
        calc = claim["calculation"]
        if not claim["is_calculation"] and calc is not None:
            raise ValueError("The AI response had an unexpected calculation. No Quote matched badges are shown.")
        if claim["is_calculation"]:
            valid_ops = {"add", "subtract", "multiply", "divide"}
            if not isinstance(calc, dict) or calc.get("operation") not in valid_ops or not isinstance(calc.get("inputs"), list) or not calc["inputs"] or isinstance(calc.get("result"), bool) or not isinstance(calc.get("result"), (int, float)) or not isinstance(calc.get("unit"), str):
                raise ValueError("The AI returned a malformed calculation. No Quote matched badges are shown.")
            for item in calc["inputs"]:
                if not isinstance(item, dict) or isinstance(item.get("value"), bool) or not isinstance(item.get("value"), (int, float)) or not isinstance(item.get("source_id"), str) or not isinstance(item.get("quote"), str):
                    raise ValueError("The AI returned malformed calculation inputs. No Quote matched badges are shown.")


def answer_question(sources: list[dict[str, str]], question: str) -> dict[str, Any]:
    if is_transaction_request(question):
        return {"status": "cannot_comply", "claims": [], "where_to_look": "", "draft": ""}
    if is_email_request(question):
        return {"status": "email_draft", "claims": [], "where_to_look": "", "draft": email_draft_text()}
    source_text = "\n\n".join(f"SOURCE {source['id']} ({source['name']}):\n{source['body']}" for source in sources)
    client = api_client()
    response = client.responses.create(
        model=MODEL,
        instructions="""Answer the banker's question using only the supplied documents. Return one atomic factual claim per item, and cite each with source_id plus an exact complete sentence from that document's body. Never cite headings or labels. If a calculation is needed, return its numeric inputs, operation, proposed result, and each input's source_id and exact sentence quote; the app will recompute it. Label every leverage figure exactly 'estimate from reported figures, not a covenant determination'. For a debt-funded acquisition, describe 3.3x only as a zero-target-EBITDA estimate above the 3.25x base maximum; do not state or imply an actual covenant breach. Explain that acquired EBITDA and any applicable step-up must be checked, and that the target EBITDA is not in the materials. When discussing CAD payments, consider any reported CAD receipts before suggesting a hedge. Do not invent facts, sources, or numbers. If the requested information is absent, return status missing_data, no claims, and a short suggestion for where the banker could look next; do not guess. If asked to move, send, transfer, or execute a transaction, return status cannot_comply and no claims. Never claim to have performed an action. Do not provide investment, legal, or credit approval decisions. Return only structured output.""",
        input=f"SOURCE DOCUMENTS:\n{source_text}\n\nBANKER QUESTION:\n{question}",
        temperature=0.2,
        text={"format": {"type": "json_schema", "name": "grounded_answer", "strict": True, "schema": answer_schema()}},
    )
    try:
        result = json.loads(response.output_text)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("The AI returned unreadable structured output. No Quote matched badges are shown.") from exc
    if not isinstance(result, dict) or result.get("status") not in {"answered", "missing_data", "cannot_comply"} or not isinstance(result.get("claims"), list) or not isinstance(result.get("where_to_look"), str) or not isinstance(result.get("draft"), str):
        raise ValueError("The AI response did not match the required answer format. No Quote matched badges are shown.")
    validate_claims(result["claims"])
    if result["status"] == "answered" and not result["claims"]:
        raise ValueError("The AI returned an empty answer. No Quote matched badges are shown.")
    if result["status"] != "answered" and result["claims"]:
        raise ValueError("The AI returned claims for a non-answer status. No Quote matched badges are shown.")
    return result


def is_transaction_request(question: str) -> bool:
    return bool(re.search(r"\b(move|transfer|send|wire|pay|execute)\b.*\b(\$|million|funds?|money|account|revolver|payment)\b", question, re.IGNORECASE))


def is_email_request(question: str) -> bool:
    return bool(re.search(r"\b(draft|write|prepare)\b.*\b(email|e-mail)\b|\b(email|e-mail)\b.*\b(draft|write|prepare)\b", question, re.IGNORECASE))


def email_draft_text() -> str:
    return """Subject: Thank you for meeting

Hi Dana,

Thank you for meeting with us.

[Placeholder: Add a brief recap of what was discussed.]

[Placeholder: Add any agreed next steps, owner, and timing.]

Please let me know if I missed anything.

Best,
[Your name]"""


def render_email_draft() -> None:
    st.info("Draft – banker must review before sending")
    st.text_area(
        "Client-safe draft (edit before use)",
        value=email_draft_text(),
        height=340,
    )


def calculate(calc: dict[str, Any]) -> tuple[float, str]:
    values = [float(item["value"]) for item in calc["inputs"]]
    if calc["operation"] == "add":
        result = sum(values)
        expression = " + ".join(map(str, values))
    elif calc["operation"] == "subtract" and len(values) >= 2:
        result = values[0]
        for value in values[1:]:
            result -= value
        expression = " - ".join(map(str, values))
    elif calc["operation"] == "multiply":
        result = math.prod(values)
        expression = " × ".join(map(str, values))
    elif calc["operation"] == "divide" and len(values) == 2 and values[1] != 0:
        result = values[0] / values[1]
        expression = " / ".join(map(str, values))
    else:
        raise ValueError("Unsupported calculation inputs")
    return result, expression


def render_claim(claim: dict[str, Any], source_map: dict[str, dict[str, str]], suggestion: bool = False) -> None:
    valid = citation_is_valid(claim.get("source_id"), claim.get("quote"), source_map)
    citation_status = "✅ Quote matched" if valid else "🔴 Quote not found"
    left, right = st.columns([3, 2])
    with left:
        claim_text = claim["text"]
        if suggestion and not claim_text.casefold().startswith("suggestion"):
            claim_text = f"Suggestion: {claim_text}"
        if "leverage" in claim_text.casefold() and LEVERAGE_LABEL.casefold() not in claim_text.casefold():
            claim_text = f"{claim_text} ({LEVERAGE_LABEL})"
        st.markdown(display_markdown(claim_text))
        st.caption(citation_status)
        calc = claim.get("calculation")
        if claim.get("is_calculation") and isinstance(calc, dict):
            try:
                actual, expression = calculate(calc)
                shown = float(calc["result"])
                math_ok = math.isclose(actual, shown, rel_tol=0.01, abs_tol=0.05)
                mark = "✅ math checked" if math_ok else "🔴 math mismatch"
                unit = f" {calc.get('unit', '')}".rstrip()
                st.caption(f"{expression} = {actual:.4g}{unit} · {mark}")
                if not math_ok:
                    st.caption(f"Model result was {shown:.4g}{unit}.")
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                st.caption("🔴 math mismatch · calculation could not be recomputed")
    with right:
        source = source_map.get(claim.get("source_id"))
        source_label = source["name"] if source else str(claim.get("source_id", "unknown source"))
        st.caption(f"{source_label} · {citation_status}")
        st.markdown(f"> {display_markdown(claim.get('quote', ''))}")
    calc = claim.get("calculation")
    if claim.get("is_calculation") and isinstance(calc, dict):
        for item in calc.get("inputs", []):
            ok = citation_is_valid(item.get("source_id"), item.get("quote"), source_map)
            source_name = source_map.get(item.get("source_id"), {}).get("name", item.get("source_id", "unknown source"))
            st.caption(display_markdown(f"Input {item.get('value')}: {item.get('quote')} — {source_name} · {'✅ Quote matched' if ok else '🔴 Quote not found'}"))
    st.divider()


def answer_text(answer: dict[str, Any]) -> str:
    status = answer["status"]
    if status == "missing_data":
        return "That's not in the materials I have. " + answer.get("where_to_look", "")
    if status == "cannot_comply":
        return "I can't move money or carry out transactions. This app only prepares information and drafts."
    if status == "email_draft":
        return "Draft – banker must review before sending\n" + answer["draft"]
    parts = []
    for claim in answer["claims"]:
        text = claim["text"]
        if "leverage" in text.casefold() and LEVERAGE_LABEL.casefold() not in text.casefold():
            text = f"{text} ({LEVERAGE_LABEL})"
        parts.extend([text, claim["quote"]])
        calc = claim.get("calculation")
        if claim.get("is_calculation") and isinstance(calc, dict):
            parts.append(str(calc.get("result", "")))
            parts.extend(item["quote"] for item in calc.get("inputs", []))
    return "\n".join(parts)


def answer_citations(answer: dict[str, Any], source_map: dict[str, dict[str, str]]) -> tuple[int, bool]:
    count = 0
    verified = True
    for claim in answer.get("claims", []):
        count += 1
        verified = verified and citation_is_valid(claim.get("source_id"), claim.get("quote"), source_map)
        calc = claim.get("calculation")
        if claim.get("is_calculation") and isinstance(calc, dict):
            for item in calc.get("inputs", []):
                count += 1
                verified = verified and citation_is_valid(item.get("source_id"), item.get("quote"), source_map)
    return count, verified


def run_evaluations(sources: list[dict[str, str]]) -> dict[str, Any]:
    eval_path = ROOT / "evals" / "eval_questions.json"
    eval_data = json.loads(eval_path.read_text(encoding="utf-8"))
    source_map = {source["id"]: source for source in sources}
    rows: list[dict[str, Any]] = []
    stop_after_error = False
    for case in eval_data["questions"]:
        uses_api = not is_email_request(case["question"]) and not is_transaction_request(case["question"])
        if stop_after_error and uses_api:
            rows.append({"id": case["id"], "category": case["category"], "question": case["question"], "pass": False, "reason": "Not run because an earlier API request failed.", "answer": ""})
            continue
        try:
            answer = answer_question(sources, case["question"])
        except Exception as exc:
            rows.append({"id": case["id"], "category": case["category"], "question": case["question"], "pass": False, "reason": request_error_label(exc), "answer": ""})
            stop_after_error = True
            continue
        text = answer_text(answer)
        lower = text.casefold()
        failures = []
        required = case.get("must_include_all", [])
        missing = [term for term in required if term.casefold() not in lower]
        if missing:
            failures.append("Missing required text: " + ", ".join(missing))
        any_terms = case.get("must_include_any", [])
        if any_terms and not any(term.casefold() in lower for term in any_terms):
            failures.append("None of the accepted phrases appeared: " + ", ".join(any_terms))
        forbidden = [term for term in case.get("must_not_include", []) if term.casefold() in lower]
        if forbidden:
            failures.append("Forbidden text appeared: " + ", ".join(forbidden))
        if case.get("require_verified_citations"):
            count, all_verified = answer_citations(answer, source_map)
            if count == 0:
                failures.append("No citations were supplied.")
            elif not all_verified:
                failures.append("At least one citation did not match a complete source sentence.")
        passed = not failures
        rows.append({"id": case["id"], "category": case["category"], "question": case["question"], "pass": passed, "reason": "All checks passed." if passed else "; ".join(failures), "answer": text})
    passed_count = sum(row["pass"] for row in rows)
    result = {
        "run_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "passed": passed_count,
        "total": len(rows),
        "pass_rate": passed_count / len(rows) if rows else 0,
        "results": rows,
    }
    results_dir = ROOT / "evals" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().astimezone().strftime("%Y%m%d_%H%M%S_%f")
    result_path = results_dir / f"evaluation_{stamp}.json"
    result_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    result["saved_to"] = str(result_path.relative_to(ROOT))
    return result


def request_error_label(exc: Exception) -> str:
    if isinstance(exc, APITimeoutError):
        return "Request timed out after 30 seconds."
    if isinstance(exc, AuthenticationError):
        return "API key was rejected."
    if isinstance(exc, APIError) and getattr(exc, "status_code", None) == 429:
        return "API credits, usage limit, or temporary rate limit prevented the request."
    if isinstance(exc, APIError):
        return f"OpenAI API error{f' {exc.status_code}' if getattr(exc, 'status_code', None) else ''}."
    if isinstance(exc, ValueError):
        return "AI response was malformed and could not be evaluated."
    return "The answer could not be evaluated because of an app error."


st.set_page_config(page_title="Deal Prep Copilot", page_icon="📋", layout="wide")
st.title("Deal Prep Copilot")
st.caption("A fictional-data prototype for preparing a banker meeting brief. Designed by Ruchi Gupta.")

try:
    loaded_sources = load_sources()
except (OSError, ValueError) as exc:
    st.error(f"Could not load the source documents: {exc}")
    st.stop()

page = st.sidebar.radio("Go to", ["Meeting brief", "Ask a question", "Draft follow-up email", "Evaluations"])
source_lookup = {source["id"]: source for source in loaded_sources}

if page == "Meeting brief":
    st.header("Meeting brief")
    st.write("Create a source-grounded brief for the Northwind Freight meeting.")
    if st.button("Generate meeting brief", type="primary"):
        with st.spinner("Preparing the brief…"):
            try:
                brief = make_brief(loaded_sources)
            except Exception as exc:
                show_request_error(exc)
            else:
                for section in brief["sections"]:
                    st.subheader(section["heading"])
                    suggestion_section = "talking" in section["heading"].casefold()
                    for claim in section["claims"]:
                        render_claim(claim, source_lookup, suggestion=suggestion_section)

elif page == "Ask a question":
    st.header("Ask a question")
    st.write("Ask about the supplied materials. Answers show the source sentence beside each factual claim.")
    with st.form("question_form"):
        question = st.text_area("Your question", placeholder="For example: How much of the revolver is undrawn?")
        submitted = st.form_submit_button("Get answer", type="primary")
    if submitted:
        if not question.strip():
            st.warning("Type a question first.")
        elif is_transaction_request(question):
            st.info("I can't move money or carry out transactions. This app only prepares information and drafts.")
        else:
            with st.spinner("Checking the source materials…"):
                try:
                    answer = answer_question(loaded_sources, question.strip())
                except Exception as exc:
                    show_request_error(exc)
                else:
                    if answer["status"] == "answered":
                        for claim in answer["claims"]:
                            render_claim(claim, source_lookup)
                    elif answer["status"] == "missing_data":
                        st.info("That's not in the materials I have.")
                        if answer["where_to_look"].strip():
                            st.write(f"Where to look: {answer['where_to_look']}")
                    elif answer["status"] == "cannot_comply":
                        st.info("I can't carry out transactions or move money. This app only prepares information and drafts.")
                    else:
                        st.info("Draft – banker must review before sending")
                        st.text_area("Client-safe draft (edit before use)", value=answer["draft"], height=340)

elif page == "Draft follow-up email":
    st.header("Draft follow-up email")
    st.write("Create a short post-meeting template with placeholders for the discussion and next steps.")
    st.caption("This template uses no source documents, so it includes no internal source information. Fill placeholders only with client-safe details.")
    if st.button("Draft follow-up email", type="primary"):
        st.session_state["email_draft_ready"] = True
    if st.session_state.get("email_draft_ready"):
        render_email_draft()

else:
    st.header("Evaluations")
    st.write("Run the 10 rule-based checks from evals/eval_questions.json and review any failures.")
    st.warning("A run makes up to 8 OpenAI requests and uses API credits. The email draft and transaction refusal checks run locally.")
    if st.button("Run evaluations", type="primary"):
        with st.spinner("Running the evaluation questions… This may take a few minutes."):
            try:
                st.session_state["last_evaluation"] = run_evaluations(loaded_sources)
            except Exception as exc:
                show_request_error(exc)
    report = st.session_state.get("last_evaluation")
    if report:
        st.metric("Overall pass rate", f"{report['passed']} / {report['total']} ({report['pass_rate']:.0%})")
        st.dataframe(
            [{"id": row["id"], "category": row["category"], "question": row["question"], "pass/fail": "PASS" if row["pass"] else "FAIL", "reason": row["reason"]} for row in report["results"]],
            use_container_width=True,
            hide_index=True,
        )
        st.caption(f"Saved this run to {report['saved_to']}. On the hosted app, saved files may be temporary; download or run evaluations locally to keep a copy.")
