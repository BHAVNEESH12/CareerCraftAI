import streamlit as st
import streamlit.components.v1 as components
from utils.api_manager import generate_text, transcribe_audio, AllProvidersFailedError
from utils.prompts import INTERVIEW_QUESTION_SYSTEM_PROMPT, INTERVIEW_EVAL_SYSTEM_PROMPT
from utils.helpers import safe_json_parse
from utils.report_pdf import build_interview_report_pdf

WEBCAM_HTML = """
<div style="border-radius:20px;overflow:hidden;border:1px solid rgba(255,255,255,0.12);
            background:#000;position:relative;">
  <video id="cc_self_view" autoplay playsinline muted
         style="width:100%;height:260px;object-fit:cover;transform:scaleX(-1);"></video>
  <div style="position:absolute;top:10px;left:10px;background:rgba(0,0,0,0.55);
              padding:4px 10px;border-radius:8px;color:#fff;font-size:0.75rem;
              font-family:sans-serif;">
    <span style="color:#EF4444;">●</span> You (Live)
  </div>
  <div id="cc_cam_error" style="display:none;position:absolute;inset:0;color:#aaa;
       font-family:sans-serif;font-size:0.85rem;align-items:center;justify-content:center;
       text-align:center;padding:14px;">
       Camera permission needed — click "Allow" in the top-left of your browser.
  </div>
</div>
<script>
  const video = document.getElementById('cc_self_view');
  const errBox = document.getElementById('cc_cam_error');
  navigator.mediaDevices.getUserMedia({ video: true, audio: false })
    .then(stream => { video.srcObject = stream; })
    .catch(err => {
      errBox.style.display = 'flex';
      video.style.display = 'none';
      console.log('Camera error:', err);
    });
</script>
"""


def _interviewer_card(speaking: bool, question_text: str = None):
    speaking_class = "cc-speaking" if speaking else ""
    q_html = f'<p style="color:#E5E7EB;font-size:1.02rem;margin-top:14px;line-height:1.5;">“{question_text}”</p>' if question_text else '<p style="color:#9CA3AF;margin-top:14px;">Waiting for the interview to begin...</p>'
    st.markdown(f"""
    <div class="cc-call-frame {speaking_class}">
        <div class="cc-avatar-ring">🎙️</div>
        <div style="font-weight:700;color:#E5E7EB;">Alex Reddy</div>
        <div style="color:#A5B4FC;font-size:0.82rem;">Senior Interviewer · AI</div>
        <div style="margin-top:6px;"><span class="cc-live-dot"></span><span style="color:#9CA3AF;font-size:0.78rem;">LIVE INTERVIEW</span></div>
        {q_html}
    </div>
    """, unsafe_allow_html=True)


def render():
    st.markdown("""
    <div class="cc-card">
        <span class="cc-badge">🎥 Module 4</span>
        <h3 style="margin-top:8px;">AI Mock Interviewer — Live Video-Call Style</h3>
        <p style="color:#9CA3AF;">A real webcam self-view + voice-based answers, just like a real online interview.
        After every answer the AI immediately asks the next question, and at the end you get a full detailed report.</p>
    </div>
    """, unsafe_allow_html=True)

    if not st.session_state["interview_started"]:
        _render_setup_screen()
    elif st.session_state["interview_finished"]:
        _render_report_screen()
    else:
        _render_live_interview()


def _render_setup_screen():
    with st.form("interview_setup"):
        col1, col2 = st.columns(2)
        with col1:
            candidate_name = st.text_input("Your Name", value=st.session_state.get("resume_json", {}).get("name", "") if st.session_state.get("resume_json") else "")
            target_role = st.text_input("Target Role", value=st.session_state.get("target_role", ""), placeholder="e.g. Frontend Developer")
        with col2:
            level = st.select_slider("Experience Level", options=["Fresher", "0-1 Years", "1-3 Years", "3+ Years"], value="Fresher")
            num_q = st.slider("Number of Questions", 4, 10, 6)

        st.caption("🎙️ Once the interview starts, you'll answer by voice (using the mic recorder).")
        start = st.form_submit_button("📞 Start Live Interview", use_container_width=True)

    if start:
        if not target_role.strip():
            st.warning("⚠️ Please enter a target role first.")
            return
        st.session_state["candidate_name"] = candidate_name or "Candidate"
        st.session_state["target_role"] = target_role
        st.session_state["experience_level"] = level
        st.session_state["interview_max_questions"] = num_q
        st.session_state["interview_started"] = True
        st.session_state["interview_finished"] = False
        st.session_state["interview_transcript"] = []
        st.session_state["interview_question_count"] = 0
        st.session_state["current_question"] = None
        st.rerun()


def _generate_next_question():
    role = st.session_state["target_role"]
    level = st.session_state["experience_level"]
    qnum = st.session_state["interview_question_count"] + 1
    total = st.session_state["interview_max_questions"]
    transcript = st.session_state["interview_transcript"]

    history_text = "\n".join(
        [f"Q{i+1}: {t['question']}\nCandidate answered: {t['answer']}" for i, t in enumerate(transcript)]
    ) or "No questions asked yet — this is the opening question."

    user_prompt = f"""
    Target role: {role}
    Candidate experience level: {level}
    This will be question number {qnum} out of {total} total questions.
    {"This is the FINAL question of the interview — make it a natural closing question (e.g. about questions they have, or a wrap-up behavioral question)." if qnum == total else ""}

    Interview so far:
    {history_text}

    Ask the next question now.
    """
    try:
        question = generate_text(INTERVIEW_QUESTION_SYSTEM_PROMPT, user_prompt, temperature=0.8)
        return question.strip().strip('"')
    except AllProvidersFailedError as e:
        st.error(f"⚠️ The AI couldn't respond right now: {e}")
        return None


def _render_live_interview():
    qnum = st.session_state["interview_question_count"]
    total = st.session_state["interview_max_questions"]

    st.progress(qnum / total, text=f"Question {qnum} of {total}")

    col_ai, col_you = st.columns(2)

    with col_ai:
        if st.session_state["current_question"] is None:
            with st.spinner("Alex is thinking of a question..."):
                q = _generate_next_question()
                if q is None:
                    return
                st.session_state["current_question"] = q
        _interviewer_card(speaking=True, question_text=st.session_state["current_question"])

    with col_you:
        components.html(WEBCAM_HTML, height=280)

    st.markdown("###  🎙️ Record your answer")
    audio_value = st.audio_input("Record your answer", key=f"audio_{qnum}")

    col_a, col_b = st.columns([3, 1])
    with col_a:
        submit_answer = st.button("➡️ Submit Answer & Next Question", use_container_width=True, disabled=(audio_value is None))
    with col_b:
        end_early = st.button("🛑 End Interview", use_container_width=True)

    if end_early:
        _finish_interview()
        return

    if submit_answer and audio_value is not None:
        with st.spinner("Transcribing your answer... 🎧"):
            try:
                audio_bytes = audio_value.read()
                answer_text = transcribe_audio(audio_bytes, filename="answer.wav")
            except AllProvidersFailedError as e:
                st.error(f"⚠️ Transcription failed: {e}")
                return

        st.session_state["interview_transcript"].append({
            "question": st.session_state["current_question"],
            "answer": answer_text,
        })
        st.session_state["interview_question_count"] += 1
        st.session_state["current_question"] = None

        if st.session_state["interview_question_count"] >= total:
            _finish_interview()
        else:
            st.rerun()


def _finish_interview():
    st.session_state["interview_started"] = True
    st.session_state["interview_finished"] = True
    st.rerun()


def _render_report_screen():
    st.markdown("### 🏁 Interview Complete!")
    transcript = st.session_state["interview_transcript"]

    if not transcript:
        st.warning("No answers were recorded — a report can't be generated.")
        if st.button("🔄 Start New Interview"):
            _reset_interview()
        return

    if st.session_state["interview_evaluation"] is None:
        with st.spinner("Evaluating your interview and building the full report... 📊"):
            transcript_text = "\n\n".join(
                [f"Q{i+1}: {t['question']}\nCandidate's spoken answer (transcribed): {t['answer']}" for i, t in enumerate(transcript)]
            )
            user_prompt = f"""
            Target role: {st.session_state['target_role']}
            Experience level: {st.session_state['experience_level']}

            Full interview transcript:
            {transcript_text}

            Evaluate this interview now.
            """
            try:
                raw = generate_text(INTERVIEW_EVAL_SYSTEM_PROMPT, user_prompt, temperature=0.4)
                evaluation = safe_json_parse(raw)
                st.session_state["interview_evaluation"] = evaluation

                pdf_bytes = build_interview_report_pdf(
                    st.session_state.get("candidate_name", "Candidate"),
                    st.session_state["target_role"],
                    evaluation,
                )
                st.session_state["interview_report_pdf"] = pdf_bytes
            except AllProvidersFailedError as e:
                st.error(f"⚠️ Evaluation failed: {e}")
                return
            except Exception as e:
                st.error(f"⚠️ Something went wrong: {e}")
                return

    evaluation = st.session_state["interview_evaluation"]
    if evaluation:
        _render_evaluation(evaluation)

    st.markdown("---")
    if st.button("🔄 Start a New Interview", use_container_width=True):
        _reset_interview()


def _render_evaluation(evaluation: dict):
    from utils.helpers import score_color

    score = evaluation.get("overall_score", 0)
    color = score_color(score)
    verdict = evaluation.get("hireability_verdict", "-")

    c1, c2 = st.columns([1, 2])
    with c1:
        st.markdown(f"""
        <div class="cc-card" style="text-align:center;">
            <div style="font-size:0.85rem;color:#9CA3AF;">OVERALL SCORE</div>
            <div style="font-size:3rem;font-weight:800;color:{color};">{score}<span style="font-size:1.2rem;">/100</span></div>
            <div class="cc-badge" style="margin-top:6px;">{verdict}</div>
        </div>
        """, unsafe_allow_html=True)

    cats = evaluation.get("category_scores", {})
    with c2:
        cols = st.columns(len(cats)) if cats else []
        for col, (k, v) in zip(cols, cats.items()):
            col.metric(k.replace("_", " ").title(), f"{v}/100")

    col_s, col_i = st.columns(2)
    with col_s:
        st.write("**💪 Top Strengths**")
        for s in evaluation.get("top_3_strengths", []):
            st.markdown(f"- ✅ {s}")
    with col_i:
        st.write("**📈 Areas to Improve**")
        for i in evaluation.get("top_3_improvement_areas", []):
            st.markdown(f"- 🔧 {i}")

    if evaluation.get("recommended_next_steps"):
        st.write("**🚀 Recommended Next Steps**")
        for s in evaluation["recommended_next_steps"]:
            st.markdown(f"- {s}")

    with st.expander("📝 Question-by-question feedback"):
        for i, q in enumerate(evaluation.get("per_question_feedback", []), 1):
            st.markdown(f"**Q{i}. {q.get('question','')}**")
            st.caption(f"Your answer (summary): {q.get('answer_summary','')}")
            st.markdown(f"✅ {q.get('what_was_good','')}")
            st.markdown(f"🔧 {q.get('what_to_improve','')}")
            st.markdown("---")

    if st.session_state.get("interview_report_pdf"):
        st.download_button(
            "📥 Download Full Interview Report (PDF)",
            data=st.session_state["interview_report_pdf"],
            file_name="Interview_Performance_Report.pdf",
            mime="application/pdf",
            use_container_width=True,
        )


def _reset_interview():
    st.session_state["interview_started"] = False
    st.session_state["interview_finished"] = False
    st.session_state["interview_transcript"] = []
    st.session_state["interview_question_count"] = 0
    st.session_state["current_question"] = None
    st.session_state["interview_evaluation"] = None
    st.session_state["interview_report_pdf"] = None
    st.rerun()
