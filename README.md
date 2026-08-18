# 🚀 CareerCraft AI

**From classroom to placement — everything in one place.**

CareerCraft AI is a Streamlit app that covers a college student's entire
career-prep journey — from building a roadmap, to a resume, an ATS score
check, a mock interview, and job matching. This is my B.Tech capstone
project (MirAI School of Technology).

[![Streamlit](https://img.shields.io/badge/Built%20with-Streamlit-FF4B4B?style=flat-square&logo=streamlit)](https://streamlit.io)
[![Gemini](https://img.shields.io/badge/AI-Gemini%202.5-4285F4?style=flat-square&logo=google)](https://ai.google.dev)
[![Groq](https://img.shields.io/badge/AI-Groq%20LPU-F55036?style=flat-square)](https://groq.com)
[![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)]()

**🔴 Live demo:** _your-deployed-app-link-here_

```bash
$ streamlit run app.py

  You can now view your Streamlit app in your browser.

  Local URL:   http://localhost:8501
  Network URL: http://192.168.1.4:8501

$ git log --oneline -6
c3f7a11 fix(api-manager): raise max_output_tokens, roadmap was truncating mid-JSON
a1c2e9f feat(mock-interview): add whisper transcription + report pdf
7b3d1aa feat(ats-scanner): st.data_editor keyword checklist + score delta
4f0e6c2 feat(roadmap): open-ended goal support + resource fallback links
9d8a2b1 feat(api-manager): 4-key gemini/groq fallback chain
1a0c3d4 chore: initial streamlit scaffold
```

📎 See [`DESIGN.md`](DESIGN.md) for the full system architecture, data flow, and
API integration strategy (Capstone Rubric Section 6).

---

## What does this app actually do?

A student's career-prep journey is normally scattered across 5-6 different
websites/tools — a roadmap here, a resume builder there, an ATS checker
somewhere else. I put everything in one place, and all of it runs on AI
(Gemini + Groq):

| Module | What it does |
|---|---|
| 🗺️ **Roadmap Generator** | Type any goal — job role, skill, exam, anything — and get a phase-wise, week-by-week roadmap with curated + live-searched resources for every topic. Past roadmaps are saved in history. |
| 📄 **ATS Resume Builder** | Give it your raw details, get back a polished, ATS-friendly PDF resume. Also includes a photo checker that tells you whether your resume photo looks professional. |
| 🎯 **ATS Scanner** | Paste your resume and a job description, get a real recruiter/ATS-style match score, missing keywords, and an editable fix-it checklist. |
| 🎥 **AI Mock Interviewer** | Turn on your webcam + mic for a live-feeling mock interview. The AI asks follow-up questions and gives a detailed performance report at the end. |
| 💼 **Opportunity Matcher** | A curated dataset of internships/jobs ranked against your skills and shown on a map. |

---

## How it works (simple version)

The student uses the app from their browser → whatever they type/upload in
the Streamlit UI is sent to the AI → the AI (Gemini or Groq) responds → that
response is shown in the UI, and a PDF is generated when needed.

```mermaid
flowchart LR
    A[👤 Student] --> B[Streamlit App]
    B --> C{AI Gateway}
    C --> D[Gemini]
    C --> E[Groq]
    D --> F[Response / Roadmap / Score]
    E --> F
    F --> B
    B --> A
```

All tabs are connected to each other — whatever you fill in one tab (like
skills) automatically carries over into other tabs, so you never have to
type it twice:

```mermaid
flowchart TD
    RB[📄 Resume Builder] -->|extracts skills| S[(Saved in this session)]
    RM[🗺️ Roadmap] -->|target goal| S
    S -->|auto-fills| ATS[🎯 ATS Scanner]
    S -->|auto-fills| OM[💼 Opportunity Matcher]
```

### Why 4 API keys?

Free-tier AI APIs hit rate limits quickly, and an error appearing mid-demo
is a bad look. So I kept 2 Gemini + 2 Groq keys — if one fails (limit
exhausted, timeout, invalid key), the app automatically tries the next key.
The user only sees an error once **all 4 keys** have failed.

```
For text generation:   Gemini #1 → Gemini #2 → Groq #1 → Groq #2
For photo checking:    Gemini #1 → Gemini #2      (Gemini only, for vision)
For voice-to-text:     Groq #1 → Groq #2           (Groq only, for Whisper)
```

---

## Folder structure

```
careercraft-ai/
├── app.py                    # Entry point — sidebar, tabs all route from here
├── requirements.txt
├── .streamlit/
│   ├── config.toml           # Dark theme
│   └── secrets.toml.example  # Template for your own API keys
├── .env.example               # Template for local development
├── assets/style.css           # Custom dark theme
├── data/
│   ├── resources.csv          # Curated learning resources for the Roadmap
│   └── opportunities.csv      # Curated jobs/internships for the Matcher
├── utils/
│   ├── api_manager.py         # 4-key rotation / fallback logic
│   ├── prompts.py             # System prompt for every AI persona
│   ├── helpers.py             # Shared session_state + JSON safety helpers
│   ├── data_loader.py         # CSV -> pandas DataFrame pipeline
│   ├── resume_pdf.py          # Builds the resume PDF
│   └── report_pdf.py          # Builds the interview report PDF
└── tabs/
    ├── roadmap.py
    ├── resume_builder.py
    ├── ats_scanner.py
    ├── mock_interview.py
    └── opportunity_matcher.py
```

---

## Roadmap module — a bit more detail

This module accepts literally any goal — it's just a text box where you can
type anything: "Data Analyst", "want to learn guitar", "UPSC prelims",
"freelance video editing" — anything at all. It isn't limited to a fixed
list; the AI builds a genuine, phase-wise roadmap for whatever goal you
give it, with milestones and topics.

A few small extras that make it easier to use:
- **Quick-pick suggestions** — if you don't have an idea, you can click a
  few popular goals to fill the field, but this is only a suggestion, not
  a restriction.
- **Resource links for every topic** — wherever curated resources exist,
  they show up, and every topic always also gets a YouTube/Google search
  link so no goal is ever left without resources.
- **History** — every roadmap you generate is saved below under "Your Past
  Roadmaps" (within the same browser session) — you can reopen or delete
  them any time.

> **Note:** History is currently session-only (it resets as soon as the app
> restarts or a new browser session starts), since the app doesn't have a
> login/database yet. Making this permanent would mean adding a small
> database (like SQLite) with user login as a next step.

---

## Setup

### 1. Clone and install

```bash
git clone https://github.com/<your-username>/careercraft-ai.git
cd careercraft-ai
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Get API keys (all free tier)

| Provider | Where to get it | What it's used for |
|---|---|---|
| Gemini #1, #2 | https://aistudio.google.com/apikey | Text generation + photo check |
| Groq #1, #2 | https://console.groq.com/keys | Text generation (backup) + voice-to-text |

> For true redundancy, create two separate Google/Groq accounts — that's
> the reason for the 4-key setup.

### 3. Configure the keys

**Local development** — copy `.env.example` to `.env` and fill in your 4 keys:
```bash
cp .env.example .env
```

**Streamlit Cloud** — copy `.streamlit/secrets.toml.example` to
`secrets.toml` (for local testing), and when deploying, paste the same keys
into the **Settings → Secrets** panel on
[share.streamlit.io](https://share.streamlit.io) (never commit the real
`secrets.toml` file).

### 4. Run it

```bash
streamlit run app.py
```

The app opens at `http://localhost:8501`. Opening the Mock Interview tab
will prompt the browser for camera/mic permission — **Allow** it.


---

## Built for

Mirai AI Summer Internship Program 2026! Capstone Project.
