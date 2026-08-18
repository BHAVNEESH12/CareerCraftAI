import uuid
from datetime import datetime
from urllib.parse import quote_plus

import streamlit as st
from utils.api_manager import generate_text, AllProvidersFailedError
from utils.prompts import ROADMAP_SYSTEM_PROMPT
from utils.helpers import safe_json_parse
from utils.data_loader import load_resources, unique_roles

RESOURCES = load_resources()
POPULAR_GOALS = unique_roles(RESOURCES)   # just used as quick-pick suggestions now,
                                           # NOT as a restriction on what you can type

MAX_HISTORY_ITEMS = 15


def render():
    st.markdown("""
    <div class="cc-card">
        <span class="cc-badge">🗺️ Module 1</span>
        <h3 style="margin-top:8px;">Career &amp; Skill Roadmap Generator</h3>
        <p style="color:#9CA3AF;">Type <b>any</b> goal — a job role, a single skill, an exam,
        even something like "learn video editing" or "prepare for GATE". Coach Nova will
        build a real, week-by-week roadmap around it, not a generic template.</p>
    </div>
    """, unsafe_allow_html=True)

    _render_quick_picks()

    with st.form("roadmap_form"):
        target_goal = st.text_input(
            "🎯 What do you want a roadmap for?",
            value=st.session_state.get("roadmap_goal_input", ""),
            placeholder="e.g. Data Analyst, freelance video editing, UPSC prelims, guitar for beginners...",
            help="Type literally anything — you're not limited to a fixed list of roles.",
        )

        col1, col2 = st.columns(2)
        with col1:
            level = st.select_slider(
                "📊 Where are you starting from?",
                options=["Complete Beginner", "Some Basics", "Intermediate", "Advanced"],
                value="Some Basics",
            )
        with col2:
            weekly_hours = st.slider("⏱️ Hours you can commit per week", 3, 40, 10)

        current_skills = st.text_area(
            "🛠️ Anything you already know (comma separated, optional)",
            placeholder="e.g. HTML, basic Python, Excel...",
            height=80,
        )

        submitted = st.form_submit_button("✨ Generate My Roadmap", use_container_width=True)

    if submitted:
        if not target_goal.strip():
            st.warning("Pehle apna goal likho — roadmap kis cheez ka banana hai? 🙂")
        else:
            st.session_state["roadmap_goal_input"] = target_goal
            st.session_state["target_role"] = target_goal
            st.session_state["experience_level"] = level
            if current_skills.strip():
                st.session_state["extracted_skills"] = [s.strip() for s in current_skills.split(",") if s.strip()]

            user_prompt = f"""
            Goal: {target_goal}
            Current level: {level}
            Already knows: {current_skills or 'Nothing specified — treat as a true beginner in this'}
            Weekly time commitment: {weekly_hours} hours

            Build a complete, phase-wise roadmap to take this person from where they are
            right now to genuinely capable at "{target_goal}", respecting their weekly
            time budget when estimating durations. This does not have to be a tech/career
            goal — take the goal exactly as given and build a real plan for it.
            """
            with st.spinner("Coach Nova is building your roadmap... 🧠"):
                try:
                    # A multi-phase roadmap (topics + milestone per phase, scaled to
                    # duration) is the single largest JSON schema in this app — the old
                    # 2048-token cap was cutting responses off mid-JSON, which silently
                    # dropped later phases/topics/resources. 8192 gives it real headroom.
                    raw = generate_text(ROADMAP_SYSTEM_PROMPT, user_prompt, temperature=0.6, max_tokens=8192)
                    data = safe_json_parse(raw)
                    st.session_state["roadmap_data"] = data
                    _save_to_history(data, target_goal, level, weekly_hours)
                except AllProvidersFailedError as e:
                    st.error(f"⚠️ All AI services are currently busy. Please try again shortly.\n\n{e}")
                except Exception as e:
                    st.error(f"⚠️ Something went wrong: {e}")

    data = st.session_state.get("roadmap_data")
    if data:
        _render_roadmap(data, st.session_state.get("target_role", ""))

    _render_history()


def _render_quick_picks():
    """Optional shortcuts — clicking one just fills the text box, it never
    restricts what the student can actually type."""
    with st.expander("💡 Need ideas? A few popular goals (optional — you can type anything)"):
        cols = st.columns(4)
        for i, goal in enumerate(POPULAR_GOALS):
            if cols[i % 4].button(goal, key=f"quickpick_{goal}", use_container_width=True):
                st.session_state["roadmap_goal_input"] = goal
                st.rerun()


def _save_to_history(data: dict, goal: str, level: str, weekly_hours: int):
    entry = {
        "id": str(uuid.uuid4()),
        "created_at": datetime.now().strftime("%d %b %Y, %I:%M %p"),
        "goal": goal,
        "level": level,
        "weekly_hours": weekly_hours,
        "data": data,
    }
    history = st.session_state.get("roadmap_history", [])
    history.insert(0, entry)
    st.session_state["roadmap_history"] = history[:MAX_HISTORY_ITEMS]


def _render_roadmap(data: dict, target_goal: str):
    st.markdown("---")
    c1, c2, c3 = st.columns(3)
    c1.metric("🎯 Goal", data.get("role", target_goal))
    c2.metric("📈 Level", data.get("current_level", "-").title())
    c3.metric("⏳ Estimated Duration", f"{data.get('estimated_weeks', '-')} weeks")

    if data.get("weak_area_focus"):
        st.markdown(f"""
        <div class="cc-card" style="border-left:3px solid #F59E0B;">
            <b>🔍 Coach Nova's Focus Area:</b> {data['weak_area_focus']}
        </div>
        """, unsafe_allow_html=True)

    phases = data.get("phases", [])
    total_weeks = sum(p.get("duration_weeks", 0) for p in phases) or 1
    elapsed = 0

    for i, phase in enumerate(phases, 1):
        elapsed += phase.get("duration_weeks", 0)
        progress_pct = min(elapsed / total_weeks, 1.0)

        with st.expander(f"**Phase {i}: {phase.get('phase_title', '')}**  ·  {phase.get('duration_weeks', '-')} weeks", expanded=(i == 1)):
            st.progress(progress_pct, text=f"Cumulative progress after this phase: {int(progress_pct*100)}%")
            st.write(f"**🎯 Goal:** {phase.get('goal', '')}")

            topics = phase.get("topics", [])
            if topics:
                st.write("**📚 Topics to cover:**")
                tag_html = " ".join([f'<span class="cc-badge" style="margin:2px;">{t}</span>' for t in topics])
                st.markdown(tag_html, unsafe_allow_html=True)

            if phase.get("milestone_project"):
                st.info(f"🏆 **Milestone / Checkpoint:** {phase['milestone_project']}")

            _render_resources_for_phase(target_goal, topics)

    st.success("✅ This roadmap's skills will also flow automatically into your Resume and Opportunity Matcher tabs!")


def _render_resources_for_phase(target_goal: str, topics: list):
    """Shows curated resources when we happen to have them for this goal,
    and ALWAYS also gives live search links so no goal is ever left without
    a way to find learning material — this is what makes free-form goals work."""

    # Curated CSV resources (best-effort match — only exists for a handful of tech roles)
    matched = [
        r for r in RESOURCES
        if r["role"].lower() in target_goal.lower() or target_goal.lower() in r["role"].lower()
    ]
    matched = [
        r for r in matched
        if any(t.lower() in r["topic"].lower() or r["topic"].lower() in t.lower() for t in topics)
    ]
    if matched:
        st.write("**🔗 Recommended Resources:**")
        for r in matched:
            lang_flag = "🇮🇳" if r["language"] == "Hindi" else "🌐"
            st.markdown(f"- {lang_flag} [{r['resource_title']}]({r['url']}) — *{r['resource_type']}*")

    # Live search links for EVERY topic — this is what makes the roadmap work
    # for any goal, not just the ones we happen to have curated data for.
    if topics:
        st.write("**🔎 Find resources for these topics:**")
        for t in topics:
            yt_url = f"https://www.youtube.com/results?search_query={quote_plus(t + ' tutorial')}"
            google_url = f"https://www.google.com/search?q={quote_plus(t + ' tutorial for beginners')}"
            st.markdown(f"- **{t}** — [YouTube]({yt_url}) · [Google]({google_url})")


def _render_history():
    history = st.session_state.get("roadmap_history", [])
    if not history:
        return

    st.markdown("---")
    st.markdown("### 📜 Your Past Roadmaps")
    st.caption("Saved for this session — reopen or reload any roadmap you've generated before.")

    for entry in history:
        label = f"{entry['goal']} · {entry['level']} · {entry['created_at']}"
        with st.expander(label):
            cols = st.columns([1, 1, 3])
            if cols[0].button("👁️ View", key=f"view_{entry['id']}", use_container_width=True):
                st.session_state["roadmap_data"] = entry["data"]
                st.session_state["target_role"] = entry["goal"]
                st.session_state["roadmap_goal_input"] = entry["goal"]
                st.rerun()
            if cols[1].button("🗑️ Delete", key=f"del_{entry['id']}", use_container_width=True):
                st.session_state["roadmap_history"] = [
                    h for h in st.session_state["roadmap_history"] if h["id"] != entry["id"]
                ]
                st.rerun()
            cols[2].write(
                f"⏳ {entry['data'].get('estimated_weeks', '-')} weeks · "
                f"⏱️ {entry['weekly_hours']} hrs/week"
            )

    if st.button("🧹 Clear all history", use_container_width=False):
        st.session_state["roadmap_history"] = []
        st.rerun()
