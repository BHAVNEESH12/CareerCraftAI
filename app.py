"""
CareerCraft AI — Enterprise Student Success & Career Hub
=========================================================
Main entry point. Sets up page config, theme, sidebar system health,
and routes between the 5 core modules via tabs.

Run locally:
    streamlit run app.py
"""

import streamlit as st
from pathlib import Path

from utils.helpers import init_session_state
from utils.api_manager import keys_status
from tabs import roadmap, resume_builder, ats_scanner, mock_interview, opportunity_matcher

st.set_page_config(
    page_title="CareerCraft AI",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()


def load_css():
    css_path = Path(__file__).parent / "assets" / "style.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)


load_css()

# ---------------------------------------------------------------------------
# Sidebar — branding + live system health (shows which API keys are loaded)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🚀 CareerCraft AI")
    st.caption("Enterprise Student Success & Career Hub")
    st.markdown("---")

    status = keys_status()
    st.markdown("#### ⚙️ System Health")
    gemini_ok = status["gemini_keys_loaded"] > 0
    groq_ok = status["groq_keys_loaded"] > 0

    st.markdown(
        f"{'🟢' if gemini_ok else '🔴'} Gemini keys loaded: **{status['gemini_keys_loaded']}/2**"
    )
    st.markdown(
        f"{'🟢' if groq_ok else '🔴'} Groq keys loaded: **{status['groq_keys_loaded']}/2**"
    )
    if status["total_keys_loaded"] == 0:
        st.error("No API keys configured! Check `.streamlit/secrets.toml` or `.env`.")
    elif status["total_keys_loaded"] < 4:
        st.warning("Some keys are missing — the app will run, but fallback capacity is reduced.")
    else:
        st.success("All 4 keys ready — full fallback capacity active.")

    st.markdown("---")
    st.markdown("#### 📦 Modules")
    st.markdown("""
    1. 🗺️ Roadmap Generator
    2. 📄 Resume Builder
    3. 🎯 ATS Scanner
    4. 🎥 Mock Interviewer
    5. 💼 Opportunity Matcher
    """)
    st.markdown("---")
    st.caption("Built with Streamlit · Gemini · Groq")
    st.caption("MirAI School of Technology — Capstone Project")

# ---------------------------------------------------------------------------
# Hero header
# ---------------------------------------------------------------------------
st.markdown("""
<div class="cc-hero">
    <h1>🚀 CareerCraft AI</h1>
    <p>From classroom to placement — one complete AI-powered career ecosystem. Build your roadmap, polish your resume,
    check your ATS score, take a live mock interview, and discover the best-fit opportunities — all in one place.</p>
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Tab navigation
# ---------------------------------------------------------------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "🗺️  Roadmap",
    "📄  Resume Builder",
    "🎯  ATS Scanner",
    "🎥  Mock Interview",
    "💼  Opportunities",
])

with tab1:
    roadmap.render()

with tab2:
    resume_builder.render()

with tab3:
    ats_scanner.render()

with tab4:
    mock_interview.render()

with tab5:
    opportunity_matcher.render()
