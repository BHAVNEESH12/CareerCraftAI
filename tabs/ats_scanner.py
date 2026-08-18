import streamlit as st
from utils.api_manager import generate_text, AllProvidersFailedError
from utils.prompts import ATS_SCANNER_SYSTEM_PROMPT
from utils.helpers import safe_json_parse, score_color


def render():
    st.markdown("""
    <div class="cc-card">
        <span class="cc-badge">🎯 Module 3</span>
        <h3 style="margin-top:8px;">Advanced ATS Resume Scanner</h3>
        <p style="color:#9CA3AF;">Paste your resume and a target Job Description —
        the AI will score it and surface missing keywords, just like a real ATS engine.</p>
    </div>
    """, unsafe_allow_html=True)

    default_resume_text = ""
    resume_json = st.session_state.get("resume_json")
    if resume_json:
        parts = [resume_json.get("summary", "")]
        for cat, items in resume_json.get("skills", {}).items():
            parts.append(f"{cat}: {', '.join(items)}")
        for exp in resume_json.get("experience", []):
            parts.append(f"{exp.get('role')} at {exp.get('company')}: " + " ".join(exp.get("bullets", [])))
        for proj in resume_json.get("projects", []):
            parts.append(f"{proj.get('name')} ({proj.get('tech_stack')}): " + " ".join(proj.get("bullets", [])))
        default_resume_text = "\n".join([p for p in parts if p])
        st.caption("💡 Your resume was auto-filled from the Resume Builder tab — feel free to edit it.")

    col1, col2 = st.columns(2)
    with col1:
        resume_text = st.text_area("📄 Your Resume (paste text)", value=default_resume_text, height=280)
    with col2:
        jd_text = st.text_area("🎯 Target Job Description (paste text)", height=280,
                                placeholder="Paste the full job description here...")

    if st.button("🔍 Scan My Resume", use_container_width=True):
        if not resume_text.strip() or not jd_text.strip():
            st.warning("⚠️ Please fill in both fields — resume and job description.")
            return

        user_prompt = f"""
        RESUME TEXT:
        {resume_text}

        JOB DESCRIPTION:
        {jd_text}

        Compare and score exactly like an ATS + recruiter would.
        """
        with st.spinner("ATS engine is scanning your resume... 🔎"):
            try:
                raw = generate_text(ATS_SCANNER_SYSTEM_PROMPT, user_prompt, temperature=0.3)
                result = safe_json_parse(raw)

                # Track score history so re-scans (e.g. after fixing your resume)
                # can show a delta — this powers the KPI metric below.
                previous_result = st.session_state.get("ats_result")
                if previous_result:
                    st.session_state["ats_previous_score"] = previous_result.get("ats_score")

                st.session_state["ats_result"] = result
                # Reset the "added to resume" checklist state for the new scan
                st.session_state["ats_keyword_checklist"] = None
            except AllProvidersFailedError as e:
                st.error(f"⚠️ All AI services are currently busy.\n\n{e}")
            except Exception as e:
                st.error(f"⚠️ Something went wrong: {e}")

    result = st.session_state.get("ats_result")
    if result:
        _render_result(result)


def _render_result(result: dict):
    st.markdown("---")
    score = result.get("ats_score", 0)
    color = score_color(score)
    previous_score = st.session_state.get("ats_previous_score")
    delta = None
    if previous_score is not None:
        delta = score - previous_score

    c1, c2 = st.columns([1, 2])
    with c1:
        st.metric(
            label="ATS MATCH SCORE",
            value=f"{score}/100",
            delta=delta if delta is not None else None,
            delta_color="normal",
            help="Re-scan after updating your resume to see how much your score improved.",
        )
        st.markdown(f"""<div style="height:2px;background:{color};border-radius:2px;margin-top:-6px;"></div>""", unsafe_allow_html=True)
    with c2:
        st.markdown(f"""
        <div class="cc-card">
            <b>📢 Verdict:</b> {result.get('verdict','')}
            <br><br>
            <b>🎙️ Recruiter's Take:</b> {result.get('recruiter_roast','')}
        </div>
        """, unsafe_allow_html=True)

    st.write("**✅ Matched Keywords**")
    matched = result.get("matched_keywords", [])
    st.markdown(" ".join([f'<span class="cc-badge cc-badge-green" style="margin:2px;">{k}</span>' for k in matched]) or "_None found_", unsafe_allow_html=True)

    missing = result.get("missing_keywords", [])
    if missing:
        st.write("**❌ Missing Keywords — check off as you add them to your resume**")

        if st.session_state.get("ats_keyword_checklist") is None:
            st.session_state["ats_keyword_checklist"] = [
                {"Keyword": k, "Added to Resume?": False} for k in missing
            ]

        edited = st.data_editor(
            st.session_state["ats_keyword_checklist"],
            column_config={
                "Keyword": st.column_config.TextColumn("Missing Keyword", disabled=True),
                "Added to Resume?": st.column_config.CheckboxColumn("Added to Resume?", default=False),
            },
            hide_index=True,
            use_container_width=True,
            key="ats_keyword_editor",
        )
        st.session_state["ats_keyword_checklist"] = edited

        done_count = sum(1 for row in edited if row["Added to Resume?"])
        total = len(edited)
        st.progress(done_count / total if total else 0, text=f"{done_count}/{total} keywords addressed")
        if done_count == total and total > 0:
            st.success("🎉 All missing keywords checked off! Re-scan above to confirm your new score.")
    else:
        st.success("✅ No missing keywords — great match!")

    if result.get("formatting_issues"):
        st.write("**⚠️ Formatting Issues**")
        for f in result["formatting_issues"]:
            st.markdown(f"- {f}")

    if result.get("quick_fixes"):
        st.write("**🛠️ Quick Fixes**")
        for f in result["quick_fixes"]:
            st.markdown(f"- {f}")
