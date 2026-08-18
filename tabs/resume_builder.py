import streamlit as st
import json
from utils.api_manager import generate_text, generate_vision, AllProvidersFailedError
from utils.prompts import RESUME_SYSTEM_PROMPT, PHOTO_CHECK_SYSTEM_PROMPT
from utils.helpers import safe_json_parse, score_color
from utils.resume_pdf import build_resume_pdf


def render():
    st.markdown("""
    <div class="cc-card">
        <span class="cc-badge">📄 Module 2</span>
        <h3 style="margin-top:8px;">Professional ATS Resume Builder</h3>
        <p style="color:#9CA3AF;">Enter your raw details — the AI will rewrite them into
        corporate-standard, ATS-compliant bullet points and generate a polished PDF.</p>
    </div>
    """, unsafe_allow_html=True)

    with st.form("resume_form"):
        col1, col2 = st.columns(2)
        with col1:
            name = st.text_input("Full Name*", placeholder="Aditya Sharma")
            title = st.text_input("Target Title", placeholder="Frontend Developer")
            email = st.text_input("Email*", placeholder="aditya@email.com")
            phone = st.text_input("Phone", placeholder="+91 98765 43210")
        with col2:
            location = st.text_input("Location", placeholder="Faridabad, Haryana")
            linkedin = st.text_input("LinkedIn URL", placeholder="linkedin.com/in/aditya")
            github = st.text_input("GitHub URL", placeholder="github.com/aditya")

        summary_input = st.text_area(
            "About yourself (a rough 2-3 lines is fine)",
            placeholder="Final year CS student, built 3 web projects, one internship, strong in React...",
            height=80,
        )
        skills_input = st.text_area(
            "Skills (comma separated, group with : if you like)",
            placeholder="Languages: Python, JavaScript | Frameworks: React, Node.js | Tools: Git, Figma",
            height=70,
        )
        experience_input = st.text_area(
            "Work Experience / Internships (raw notes, one per line is fine)",
            placeholder="Intern at XYZ Corp, June-Aug 2025, built a dashboard, worked on bug fixes...",
            height=90,
        )
        projects_input = st.text_area(
            "Projects (a raw description is fine, the AI will polish it)",
            placeholder="Built an expense tracker app using React and Firebase, has login and charts...",
            height=90,
        )
        education_input = st.text_area(
            "Education",
            placeholder="B.Tech CSE, XYZ College, 2022-2026, CGPA 8.2",
            height=60,
        )
        extras_input = st.text_area(
            "Certifications / Achievements (optional)",
            placeholder="Google Data Analytics Certificate, Winner - college hackathon 2024...",
            height=60,
        )

        submitted = st.form_submit_button("✨ Build My Resume", use_container_width=True)

    if submitted:
        if not name or not email:
            st.warning("⚠️ Name and Email are required.")
            return

        raw_payload = f"""
        Name: {name}
        Target Title: {title}
        Contact: email={email}, phone={phone}, location={location}, linkedin={linkedin}, github={github}
        About: {summary_input}
        Skills (raw): {skills_input}
        Experience (raw): {experience_input}
        Projects (raw): {projects_input}
        Education (raw): {education_input}
        Certifications/Achievements (raw): {extras_input}

        Turn this raw information into the polished JSON resume schema.
        """
        with st.spinner("Our elite resume writer is formatting your resume... ✍️"):
            try:
                raw = generate_text(RESUME_SYSTEM_PROMPT, raw_payload, temperature=0.5)
                resume_json = safe_json_parse(raw)
                st.session_state["resume_json"] = resume_json

                # Extract skills into cross-tab shared state
                all_skills = []
                for v in resume_json.get("skills", {}).values():
                    all_skills.extend(v)
                st.session_state["extracted_skills"] = all_skills

                pdf_bytes = build_resume_pdf(resume_json)
                st.session_state["resume_pdf_bytes"] = pdf_bytes
                st.success("✅ Resume ready!")
            except AllProvidersFailedError as e:
                st.error(f"⚠️ All AI services are currently busy.\n\n{e}")
            except Exception as e:
                st.error(f"⚠️ Something went wrong: {e}")

    resume_json = st.session_state.get("resume_json")
    pdf_bytes = st.session_state.get("resume_pdf_bytes")

    if resume_json and pdf_bytes:
        st.markdown("---")
        col1, col2 = st.columns([1.3, 1])

        with col1:
            st.subheader("📋 Preview")
            st.markdown(f"### {resume_json.get('name', '')}")
            st.caption(resume_json.get("title", ""))
            st.write(resume_json.get("summary", ""))

            skills = resume_json.get("skills", {})
            if skills:
                st.write("**Skills**")
                for cat, items in skills.items():
                    st.markdown(f"- **{cat}:** {', '.join(items)}")

            for exp in resume_json.get("experience", []):
                st.markdown(f"**{exp.get('role','')} — {exp.get('company','')}**  \n*{exp.get('duration','')}*")
                for b in exp.get("bullets", []):
                    st.markdown(f"- {b}")

            for proj in resume_json.get("projects", []):
                st.markdown(f"**{proj.get('name','')}** — *{proj.get('tech_stack','')}*")
                for b in proj.get("bullets", []):
                    st.markdown(f"- {b}")

        with col2:
            st.subheader("⬇️ Download")
            st.download_button(
                "📥 Download Resume PDF",
                data=pdf_bytes,
                file_name=f"{resume_json.get('name','resume').replace(' ','_')}_Resume.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
            st.info("💡 This resume will now be used automatically in the **ATS Scanner** and **Opportunity Matcher** tabs.")

    st.markdown("---")
    _render_photo_checker()


def _render_photo_checker():
    st.markdown("""
    <div class="cc-card">
        <span class="cc-badge">📸 Bonus</span>
        <h4 style="margin-top:8px;">Professional Photo Checker</h4>
        <p style="color:#9CA3AF;font-size:0.88rem;">Use your camera to capture your LinkedIn / resume
        profile photo — Gemini Vision reviews lighting, background, framing, and attire formality,
        and gives you a professionalism score.</p>
    </div>
    """, unsafe_allow_html=True)

    photo = st.camera_input("Take a photo for review", key="resume_photo_input")

    if photo is not None:
        if st.button("🔍 Analyze My Photo", use_container_width=True):
            with st.spinner("Reviewing your photo for professional presentation... 📷"):
                try:
                    image_bytes = photo.getvalue()
                    raw = generate_vision(
                        PHOTO_CHECK_SYSTEM_PROMPT,
                        "Review this profile photo for professional/resume use.",
                        image_bytes,
                        mime_type="image/jpeg",
                    )
                    result = safe_json_parse(raw)
                    st.session_state["photo_check_result"] = result
                except AllProvidersFailedError as e:
                    st.error(f"⚠️ Gemini Vision is currently busy.\n\n{e}")
                except Exception as e:
                    st.error(f"⚠️ Something went wrong: {e}")

    result = st.session_state.get("photo_check_result")
    if result:
        score = result.get("professionalism_score", 0)
        color = score_color(score)
        col1, col2 = st.columns([1, 2])
        with col1:
            st.markdown(f"""
            <div class="cc-card" style="text-align:center;">
                <div style="font-size:0.8rem;color:#9CA3AF;">PROFESSIONALISM SCORE</div>
                <div style="font-size:2.4rem;font-weight:800;color:{color};">{score}<span style="font-size:1rem;">/100</span></div>
            </div>
            """, unsafe_allow_html=True)
        with col2:
            st.markdown(f"""
            <div class="cc-card">
                <b>💬 {result.get('verdict','')}</b>
            </div>
            """, unsafe_allow_html=True)

        c1, c2, c3 = st.columns(3)
        c1.markdown(f"**💡 Lighting**\n\n{result.get('lighting_feedback','')}")
        c2.markdown(f"**🖼️ Background**\n\n{result.get('background_feedback','')}")
        c3.markdown(f"**👔 Attire**\n\n{result.get('attire_feedback','')}")

        col_s, col_i = st.columns(2)
        with col_s:
            st.write("**✅ Strengths**")
            for s in result.get("strengths", []):
                st.markdown(f"- {s}")
        with col_i:
            st.write("**🔧 Improvements**")
            for i in result.get("improvements", []):
                st.markdown(f"- {i}")
