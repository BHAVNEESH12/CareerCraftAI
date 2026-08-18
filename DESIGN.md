# CareerCraft AI — Technical Design Document

MirAI School of Technology — B.Tech Streamlit & AI Capstone.
Companion to [`README.md`](README.md), written for rubric Section 6
(System Design & Documentation).

---

## 1. System Architecture

```mermaid
flowchart TB
    subgraph Client
        U[👤 Student — browser]
    end

    subgraph Streamlit["Streamlit App (app.py)"]
        direction TB
        T1[🗺️ Roadmap]
        T2[📄 Resume Builder]
        T3[🎯 ATS Scanner]
        T4[🎥 Mock Interview]
        T5[💼 Opportunity Matcher]
        SS[(st.session_state\nshared in-memory store)]
        T1 <--> SS
        T2 <--> SS
        T3 <--> SS
        T4 <--> SS
        T5 <--> SS
    end

    subgraph Gateway["utils/api_manager.py — AI Gateway"]
        FB{4-key fallback\nrouter}
        G1[Gemini Key 1]
        G2[Gemini Key 2]
        Q1[Groq Key 1]
        Q2[Groq Key 2]
        FB --> G1 --> G2 --> Q1 --> Q2
    end

    subgraph Data["utils/data_loader.py"]
        CSV[(resources.csv\nopportunities.csv)]
        PD{pandas installed?}
        CSV --> PD
        PD -->|yes| DF[pandas DataFrame]
        PD -->|no| NAT[csv.DictReader\nfallback]
    end

    subgraph PDF["utils/resume_pdf.py + report_pdf.py"]
        RL[ReportLab renderer]
    end

    U -->|HTTP| Streamlit
    T1 & T3 & T4 -->|generate_text| Gateway
    T2 -->|generate_vision\nphoto check| Gateway
    T4 -->|transcribe_audio\nWhisper| Gateway
    T1 & T5 --> Data
    T2 & T4 --> PDF
    Gateway -->|JSON string| T1 & T2 & T3 & T4
    PDF -->|downloadable .pdf| U
```

**Why this shape:** every tab is a stateless render function; all cross-tab
"memory" lives in one shared `st.session_state` dict (see §3), and every
outbound AI call goes through a single gateway module instead of each tab
calling `google.generativeai` / `groq` directly. That keeps provider logic,
retries, and key rotation in one place and makes each tab file trivial to
read and grade independently.

---

## 2. Data Flow

1. **Input** — student fills a `st.form` (Roadmap, Resume Builder) or a plain
   widget (text areas in ATS Scanner, `st.audio_input` in Mock Interview,
   `st.camera_input` for the resume photo check).
2. **Prompt assembly** — the tab module builds a per-persona *system prompt*
   (`utils/prompts.py`) and an f-string *user prompt* that injects the
   student's actual data (goal, resume text, JD text, transcribed answer).
3. **AI call** — the tab calls `generate_text()` / `generate_vision()` /
   `transcribe_audio()` in `utils/api_manager.py`, which tries Gemini Key 1 →
   Gemini Key 2 → Groq Key 1 → Groq Key 2 (text), or the Gemini-only /
   Groq-only chains for vision and speech, and only raises
   `AllProvidersFailedError` once every key has failed.
4. **Strict-JSON contract** — every text prompt forces the model to return
   raw JSON matching a fixed schema (see `_JSON_STRICT_NOTE` in
   `prompts.py`). `utils/helpers.safe_json_parse()` repairs minor
   malformations (stray fences, trailing commas, unescaped newlines) before
   `json.loads`, so one messy model response can't crash a tab.
5. **State write** — the parsed result is written into `st.session_state`
   under a tab-specific key (e.g. `ats_result`, `roadmap_history`,
   `resume_json`) and, where relevant, also copied into a shared key
   (`skills`, `target_goal`) that other tabs read on their next render —
   this is the cross-tab auto-fill described in the README.
6. **Render** — the same result dict drives `st.metric`/`st.data_editor`
   (ATS Scanner), the phase-wise expanders (Roadmap), the PDF preview
   (Resume Builder), or the live transcript + report (Mock Interview).
7. **Export (optional)** — Resume Builder and Mock Interview pipe their
   result dict into `utils/resume_pdf.py` / `utils/report_pdf.py`
   (ReportLab, single-column layout for ATS-safe parsing) and hand back a
   `BytesIO` buffer to `st.download_button`.

---

## 3. Shared State Model (`utils/helpers.py::init_session_state`)

| Key | Written by | Read by |
|---|---|---|
| `skills` | Resume Builder | ATS Scanner, Opportunity Matcher |
| `target_goal` | Roadmap | Resume Builder |
| `resume_json` | Resume Builder | ATS Scanner (auto-fill) |
| `roadmap_history` | Roadmap | Roadmap (session history list) |
| `ats_result` / `ats_previous_score` | ATS Scanner | ATS Scanner (score delta) |

Nothing here is persisted to disk — it's intentionally in-memory only for
this capstone scope (see README "Kuch honest notes" for the documented
SQLite/login upgrade path).

---

## 4. API Integration Strategy

- **Single gateway, four keys, three task types.** `api_manager.py` exposes
  exactly three functions to the rest of the app —
  `generate_text` / `generate_vision` / `transcribe_audio` — so tab code
  never touches an SDK directly.
- **Why two providers, not one.** Free-tier Gemini and Groq both rate-limit
  aggressively. Trying Gemini first (cheaper per call, strong JSON
  adherence) and silently falling through to Groq keeps a live demo from
  visibly failing mid-evaluation.
- **Why vision stays Gemini-only.** Groq's free-tier vision models were
  unreliable in testing, so the resume-photo checker (`generate_vision`)
  only ever calls Gemini — a deliberate scope limit, not an oversight.
- **Why speech-to-text stays Groq-only.** Whisper large-v3 on Groq's LPU
  hardware is fast enough for a "live" interview feel; Gemini's audio path
  wasn't used here to keep the mock-interview loop under a couple of
  seconds per turn.
- **Output token budget.** Every provider call takes a `max_tokens` argument
  (default 4096) instead of a hardcoded value. Roadmap explicitly requests
  8192, since a multi-phase, multi-week roadmap is the largest JSON schema
  the app generates — the earlier fixed 2048-token cap was silently
  truncating the AI's response mid-JSON, which meant later phases, topics,
  and resource links would simply not appear in the rendered UI.
- **Secrets handling.** `_get_key()` checks `st.secrets` first (Streamlit
  Cloud) then `os.environ` (local `.env` via `python-dotenv`), so the same
  code runs unmodified in both environments.

---

## 5. Logic Modules

| Module | Responsibility |
|---|---|
| `app.py` | Page config, theme injection, sidebar "system health" (live key count), tab routing |
| `tabs/roadmap.py` | Open-ended goal input → phase-wise AI roadmap → resource linking → session history |
| `tabs/resume_builder.py` | Structured intake form → AI-written bullets → ReportLab PDF → optional photo check |
| `tabs/ats_scanner.py` | Resume vs. JD comparison → score + keyword diff → `st.data_editor` fix-it checklist with score delta |
| `tabs/mock_interview.py` | Turn-based interview loop (webcam self-view via `getUserMedia`, `st.audio_input` for answers, Whisper transcription, follow-up question generation, final PDF report) |
| `tabs/opportunity_matcher.py` | Skill-based ranking over `opportunities.csv`, rendered on `st.map` |
| `utils/api_manager.py` | AI gateway — key rotation, provider fallback, error surfacing |
| `utils/prompts.py` | All system prompts + the shared strict-JSON contract |
| `utils/helpers.py` | `init_session_state`, `safe_json_parse`, small formatting helpers (`score_color`) |
| `utils/data_loader.py` | CSV → pandas DataFrame (fallback: `csv.DictReader`) → `list[dict]` |
| `utils/resume_pdf.py` / `report_pdf.py` | ReportLab renderers for the two downloadable PDFs |

---

## 6. Known Limitations (documented intentionally, not hidden)

- History and all session data reset on app restart — no database/login yet.
- `data/opportunities.csv` is a curated demo dataset, not a live job-board API.
- Mock Interview's webcam feed is a self-view only (`getUserMedia`); it is
  **not** sent to the AI — only the transcribed audio answer is.
