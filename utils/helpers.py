"""
helpers.py
==========
Small shared utilities used across every tab.
"""

import json
import re
import streamlit as st

try:
    from json_repair import repair_json
    _HAS_JSON_REPAIR = True
except ImportError:
    _HAS_JSON_REPAIR = False


def _manual_json_fixes(text: str) -> str:
    """
    Cheap, dependency-free repairs for the most common ways LLMs break
    strict JSON:
      1. Trailing commas before a closing } or ]
      2. Literal (unescaped) newlines inside string values — this is the
         #1 cause of "Expecting ',' delimiter" errors, because a real
         line break inside a JSON string is invalid per spec but models
         emit it constantly when writing multi-line feedback/summaries.
    """
    # 1. Remove trailing commas: ", }" or ", ]"
    text = re.sub(r",\s*([\}\]])", r"\1", text)

    # 2. Escape literal newlines/tabs that appear INSIDE string values.
    # We walk the text and only touch newlines while inside a "..." span,
    # tracking escape characters so we don't double-escape.
    out = []
    in_string = False
    escaped = False
    for ch in text:
        if in_string:
            if escaped:
                out.append(ch)
                escaped = False
            elif ch == "\\":
                out.append(ch)
                escaped = True
            elif ch == '"':
                out.append(ch)
                in_string = False
            elif ch == "\n":
                out.append("\\n")
            elif ch == "\t":
                out.append("\\t")
            else:
                out.append(ch)
        else:
            if ch == '"':
                in_string = True
            out.append(ch)
    return "".join(out)


def safe_json_parse(raw_text: str) -> dict:
    """
    LLMs occasionally wrap JSON in ```json fences, add stray text, leave
    trailing commas, or embed literal newlines inside string values (all
    invalid per strict JSON). This function tries increasingly forgiving
    repair strategies before giving up, so a single messy AI response
    doesn't crash the whole tab.

    Strategy order:
      1. Strip markdown fences, parse as-is.
      2. Extract the outermost {...} block, parse that.
      3. Apply manual regex/character-level fixes (trailing commas,
         unescaped newlines in strings), parse again.
      4. Fall back to the `json_repair` library, which handles a much
         wider range of malformed JSON than we'd want to hand-code.
    """
    if raw_text is None:
        raise ValueError("Empty response from AI.")

    text = raw_text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    match = re.search(r"\{.*\}", text, re.DOTALL)
    candidate = match.group(0) if match else text

    # Attempt 1: parse as-is
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass

    # Attempt 2: manual fixes (trailing commas, unescaped newlines in strings)
    try:
        fixed = _manual_json_fixes(candidate)
        return json.loads(fixed)
    except json.JSONDecodeError:
        pass

    # Attempt 3: json_repair library (handles far more edge cases)
    if _HAS_JSON_REPAIR:
        try:
            repaired = repair_json(candidate)
            return json.loads(repaired)
        except Exception:
            pass

    raise ValueError(
        f"AI response wasn't valid JSON even after repair attempts. "
        f"Raw start: {candidate[:200]}"
    )


def init_session_state():
    """Central place for every st.session_state default — avoids KeyErrors
    scattered across tabs and lets data flow between tabs (resume skills ->
    roadmap -> opportunity matcher)."""
    defaults = {
        # cross-tab shared context
        "extracted_skills": [],
        "target_role": "",
        "experience_level": "Beginner",

        # Tab 1: Roadmap
        "roadmap_data": None,
        "roadmap_goal_input": "",
        "roadmap_history": [],   # list of past generated roadmaps, newest first

        # Tab 2: Resume Builder
        "resume_json": None,
        "resume_pdf_bytes": None,
        "photo_check_result": None,

        # Tab 3: ATS Scanner
        "ats_result": None,
        "ats_previous_score": None,
        "ats_keyword_checklist": None,

        # Tab 4: Mock Interview
        "interview_started": False,
        "interview_finished": False,
        "interview_questions_asked": [],
        "interview_transcript": [],   # list of {"question":..., "answer":...}
        "interview_question_count": 0,
        "interview_max_questions": 6,
        "interview_evaluation": None,
        "interview_report_pdf": None,
        "current_question": None,

        # Tab 5: Opportunity Matcher
        "opportunity_matches": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def score_color(score: int) -> str:
    """Returns a hex color for score-based visual cues (metric deltas, badges)."""
    if score >= 75:
        return "#15803D"   # green
    if score >= 50:
        return "#B45309"   # amber
    return "#B91C1C"       # red
