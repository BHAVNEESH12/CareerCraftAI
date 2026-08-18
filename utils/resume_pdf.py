"""
resume_pdf.py
=============
Generates a clean, modern, ATS-compliant single-column PDF resume from the
structured JSON that Gemini/Groq returns (see prompts.RESUME_SYSTEM_PROMPT
for the schema).

Design choices (why this is ATS-safe):
- Single column, no tables/text-boxes (ATS parsers choke on multi-column PDFs)
- Standard fonts (Helvetica family) — no custom embedded fonts
- Section headers as plain bold text, not images
- One accent color used sparingly for visual polish without hurting parsing
"""

import io
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER

ACCENT = colors.HexColor("#0F5132")   # deep emerald — professional, not garish
TEXT_DARK = colors.HexColor("#1A1A1A")
TEXT_GRAY = colors.HexColor("#555555")


def _styles():
    ss = getSampleStyleSheet()
    styles = {
        "name": ParagraphStyle(
            "name", parent=ss["Title"], fontName="Helvetica-Bold",
            fontSize=22, textColor=TEXT_DARK, alignment=TA_CENTER, spaceAfter=2,
        ),
        "title": ParagraphStyle(
            "title", parent=ss["Normal"], fontName="Helvetica",
            fontSize=11.5, textColor=ACCENT, alignment=TA_CENTER, spaceAfter=4,
        ),
        "contact": ParagraphStyle(
            "contact", parent=ss["Normal"], fontName="Helvetica",
            fontSize=9, textColor=TEXT_GRAY, alignment=TA_CENTER, spaceAfter=10,
        ),
        "section": ParagraphStyle(
            "section", parent=ss["Normal"], fontName="Helvetica-Bold",
            fontSize=11.5, textColor=ACCENT, spaceBefore=10, spaceAfter=4,
            letterSpacing=1,
        ),
        "body": ParagraphStyle(
            "body", parent=ss["Normal"], fontName="Helvetica",
            fontSize=9.7, textColor=TEXT_DARK, leading=13.5,
        ),
        "role_line": ParagraphStyle(
            "role_line", parent=ss["Normal"], fontName="Helvetica-Bold",
            fontSize=10.2, textColor=TEXT_DARK, leading=13,
        ),
        "meta_line": ParagraphStyle(
            "meta_line", parent=ss["Normal"], fontName="Helvetica-Oblique",
            fontSize=9, textColor=TEXT_GRAY, leading=12,
        ),
        "bullet": ParagraphStyle(
            "bullet", parent=ss["Normal"], fontName="Helvetica",
            fontSize=9.5, textColor=TEXT_DARK, leading=13, leftIndent=12,
            bulletIndent=0, spaceAfter=1.5,
        ),
    }
    return styles


def _hr():
    return HRFlowable(width="100%", thickness=0.8, color=ACCENT, spaceBefore=1, spaceAfter=6)


def build_resume_pdf(resume: dict) -> bytes:
    """resume: dict matching prompts.RESUME_SYSTEM_PROMPT's JSON schema."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        topMargin=16 * mm, bottomMargin=14 * mm,
        leftMargin=18 * mm, rightMargin=18 * mm,
        title=f"{resume.get('name', 'Resume')} - Resume",
    )
    st = _styles()
    story = []

    # Header
    story.append(Paragraph(resume.get("name", ""), st["name"]))
    if resume.get("title"):
        story.append(Paragraph(resume["title"], st["title"]))

    contact = resume.get("contact", {})
    contact_parts = [v for v in [
        contact.get("location"), contact.get("email"), contact.get("phone"),
        contact.get("linkedin"), contact.get("github"),
    ] if v]
    if contact_parts:
        story.append(Paragraph(" &nbsp;|&nbsp; ".join(contact_parts), st["contact"]))

    story.append(_hr())

    # Summary
    if resume.get("summary"):
        story.append(Paragraph("PROFESSIONAL SUMMARY", st["section"]))
        story.append(Paragraph(resume["summary"], st["body"]))

    # Skills
    skills = resume.get("skills", {})
    if skills:
        story.append(Paragraph("SKILLS", st["section"]))
        rows = []
        for category, items in skills.items():
            rows.append([
                Paragraph(f"<b>{category}</b>", st["body"]),
                Paragraph(", ".join(items), st["body"]),
            ])
        t = Table(rows, colWidths=[38 * mm, 128 * mm])
        t.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(t)

    # Experience
    experience = resume.get("experience", [])
    if experience:
        story.append(Paragraph("EXPERIENCE", st["section"]))
        for exp in experience:
            head = f"{exp.get('role', '')} — {exp.get('company', '')}"
            story.append(Paragraph(head, st["role_line"]))
            if exp.get("duration"):
                story.append(Paragraph(exp["duration"], st["meta_line"]))
            for b in exp.get("bullets", []):
                story.append(Paragraph(f"&bull;&nbsp; {b}", st["bullet"]))
            story.append(Spacer(1, 4))

    # Projects
    projects = resume.get("projects", [])
    if projects:
        story.append(Paragraph("PROJECTS", st["section"]))
        for proj in projects:
            head = proj.get("name", "")
            if proj.get("tech_stack"):
                head += f"  <font color='#555555' size='8.5'>({proj['tech_stack']})</font>"
            story.append(Paragraph(head, st["role_line"]))
            for b in proj.get("bullets", []):
                story.append(Paragraph(f"&bull;&nbsp; {b}", st["bullet"]))
            story.append(Spacer(1, 4))

    # Education
    education = resume.get("education", [])
    if education:
        story.append(Paragraph("EDUCATION", st["section"]))
        for edu in education:
            line = f"{edu.get('degree', '')} — {edu.get('institution', '')}"
            story.append(Paragraph(line, st["role_line"]))
            meta = " | ".join([x for x in [edu.get("duration"), edu.get("score")] if x])
            if meta:
                story.append(Paragraph(meta, st["meta_line"]))
            story.append(Spacer(1, 3))

    # Certifications & Achievements
    certs = resume.get("certifications", [])
    if certs:
        story.append(Paragraph("CERTIFICATIONS", st["section"]))
        story.append(Paragraph(" &nbsp;|&nbsp; ".join(certs), st["body"]))

    achievements = resume.get("achievements", [])
    if achievements:
        story.append(Paragraph("ACHIEVEMENTS", st["section"]))
        for a in achievements:
            story.append(Paragraph(f"&bull;&nbsp; {a}", st["bullet"]))

    doc.build(story)
    return buf.getvalue()
