import streamlit as st
from utils.api_manager import generate_text, AllProvidersFailedError
from utils.prompts import SCHEME_MATCH_SYSTEM_PROMPT
from utils.helpers import safe_json_parse, score_color
from utils.data_loader import load_opportunities, unique_opportunity_types

OPPORTUNITIES = load_opportunities()
OPP_TYPES = unique_opportunity_types(OPPORTUNITIES)


def render():
    st.markdown("""
    <div class="cc-card">
        <span class="cc-badge">💼 Module 5</span>
        <h3 style="margin-top:8px;">Opportunity Matcher</h3>
        <p style="color:#9CA3AF;">A curated internship/job dataset (demo) is ranked by AI against
        your actual skills. <i>Production version would connect to live Naukri/LinkedIn/Internshala
        APIs — a curated demo dataset is used here for reliability.</i></p>
    </div>
    """, unsafe_allow_html=True)

    skills = st.session_state.get("extracted_skills", [])
    role = st.session_state.get("target_role", "")

    col1, col2 = st.columns(2)
    with col1:
        skills_text = st.text_area(
            "Your Skills",
            value=", ".join(skills) if skills else "",
            placeholder="e.g. React, Node.js, SQL...",
            height=90,
        )
    with col2:
        role_text = st.text_input("Target Role (optional filter)", value=role)
        opp_type = st.multiselect("Opportunity Type", options=OPP_TYPES, default=OPP_TYPES)

    if skills_text.strip():
        st.caption("💡 These skills auto-carried over from the Resume Builder / Roadmap tab — feel free to edit.")

    if st.button("🔍 Find My Best Matches", use_container_width=True):
        if not skills_text.strip():
            st.warning("⚠️ Please add at least a few skills.")
            return

        filtered = [o for o in OPPORTUNITIES if o["type"] in opp_type] if opp_type else OPPORTUNITIES
        if not filtered:
            st.warning("No opportunities match these filters.")
            return

        opp_list_text = "\n".join(
            f"ID {o['id']}: {o['title']} at {o['company']} ({o['type']}, {o['location']}) — Requires: {o['required_skills']}"
            for o in filtered
        )
        user_prompt = f"""
        Student's skills: {skills_text}
        Target role: {role_text or 'Not specified'}

        Candidate opportunities:
        {opp_list_text}

        Rank all of these by genuine fit.
        """
        with st.spinner("Matching opportunities... 🔎"):
            try:
                raw = generate_text(SCHEME_MATCH_SYSTEM_PROMPT, user_prompt, temperature=0.3)
                result = safe_json_parse(raw)
                st.session_state["opportunity_matches"] = {
                    "matches": result.get("ranked_matches", []),
                    "filtered_ids": [o["id"] for o in filtered],
                }
            except AllProvidersFailedError as e:
                st.error(f"⚠️ All AI services are currently busy.\n\n{e}")
            except Exception as e:
                st.error(f"⚠️ Something went wrong: {e}")

    matches_data = st.session_state.get("opportunity_matches")
    if matches_data:
        _render_matches(matches_data["matches"])


def _render_matches(matches: list):
    st.markdown("---")
    st.subheader("🏆 Your Best-Fit Opportunities")

    id_to_row = {o["id"]: o for o in OPPORTUNITIES}

    # --- Interactive map of matched opportunity locations ---
    map_rows = []
    for m in matches:
        row = id_to_row.get(m.get("opportunity_id"))
        if row and row.get("latitude") and row.get("longitude"):
            map_rows.append({"lat": row["latitude"], "lon": row["longitude"]})
    if map_rows:
        st.write("**🗺️ Where these opportunities are located**")
        st.map(map_rows, zoom=4, size=60, color="#8B5CF6")
        st.caption("📍 Remote roles are pinned to a default location for visualization — they can be worked from anywhere.")

    for m in matches:
        opp_id = m.get("opportunity_id")
        if opp_id not in id_to_row:
            continue
        row = id_to_row[opp_id]
        fit = m.get("fit_score", 0)
        color = score_color(fit)

        st.markdown(f"""
        <div class="cc-card">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;">
                <div>
                    <div style="font-weight:700;font-size:1.05rem;color:#E5E7EB;">{row['title']}</div>
                    <div style="color:#A5B4FC;font-size:0.88rem;">{row['company']} · {row['location']} · {row['type']}</div>
                    <div style="color:#9CA3AF;font-size:0.82rem;margin-top:4px;">💰 {row['stipend_salary']} &nbsp;|&nbsp; ⏳ {row['duration']}</div>
                    <div style="color:#9CA3AF;font-size:0.82rem;margin-top:4px;">🛠️ Requires: {row['required_skills']}</div>
                </div>
                <div style="text-align:center;min-width:70px;">
                    <div style="font-size:1.4rem;font-weight:800;color:{color};">{fit}%</div>
                    <div style="font-size:0.68rem;color:#9CA3AF;">FIT SCORE</div>
                </div>
            </div>
            <div style="margin-top:8px;color:#D1D5DB;font-size:0.85rem;font-style:italic;">💬 {m.get('reasoning','')}</div>
        </div>
        """, unsafe_allow_html=True)
