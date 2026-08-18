"""
report_pdf.py
=============
Generates a downloadable "Interview Performance Report" PDF after the
mock interview ends — score breakdown, per-question feedback, strengths,
improvement areas. Matches prompts.INTERVIEW_EVAL_SYSTEM_PROMPT schema.
"""

import io
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER

ACCENT = colors.HexColor("#4F46E5")   # indigo — matches app theme
GOOD = colors.HexColor("#15803D")
BAD = colors.HexColor("#B91C1C")
TEXT_DARK = colors.HexColor("#1A1A1A")
TEXT_GRAY = colors.HexColor("#555555")


def _styles():
    ss = getSampleStyleSheet()
    return {
        "h1": ParagraphStyle("h1", parent=ss["Title"], fontSize=20, textColor=TEXT_DARK,
                              alignment=TA_CENTER, spaceAfter=2, fontName="Helvetica-Bold"),
        "sub": ParagraphStyle("sub", parent=ss["Normal"], fontSize=10, textColor=TEXT_GRAY,
                               alignment=TA_CENTER, spaceAfter=12),
        "section": ParagraphStyle("section", parent=ss["Normal"], fontSize=12.5,
                                   textColor=ACCENT, fontName="Helvetica-Bold",
                                   spaceBefore=12, spaceAfter=5),
        "body": ParagraphStyle("body", parent=ss["Normal"], fontSize=9.7,
                                textColor=TEXT_DARK, leading=13.5),
        "qtitle": ParagraphStyle("qtitle", parent=ss["Normal"], fontSize=10,
                                  fontName="Helvetica-Bold", textColor=TEXT_DARK, leading=13),
        "good": ParagraphStyle("good", parent=ss["Normal"], fontSize=9.3,
                                textColor=GOOD, leading=13),
        "bad": ParagraphStyle("bad", parent=ss["Normal"], fontSize=9.3,
                               textColor=BAD, leading=13),
        "score_big": ParagraphStyle("score_big", parent=ss["Normal"], fontSize=26,
                                     fontName="Helvetica-Bold", textColor=ACCENT,
                                     alignment=TA_CENTER),
    }


def _hr():
    return HRFlowable(width="100%", thickness=0.8, color=ACCENT, spaceBefore=1, spaceAfter=6)


def build_interview_report_pdf(candidate_name: str, target_role: str, evaluation: dict) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        topMargin=16 * mm, bottomMargin=14 * mm,
        leftMargin=18 * mm, rightMargin=18 * mm,
        title="Interview Performance Report",
    )
    st = _styles()
    story = []

    story.append(Paragraph("Interview Performance Report", st["h1"]))
    story.append(Paragraph(
        f"{candidate_name} &nbsp;•&nbsp; Target Role: {target_role} &nbsp;•&nbsp; "
        f"{datetime.now().strftime('%d %b %Y')}", st["sub"]
    ))
    story.append(_hr())

    # Overall score
    story.append(Paragraph(f"{evaluation.get('overall_score', '-')}<font size=12>/100</font>", st["score_big"]))
    story.append(Paragraph(
        f"<b>Verdict:</b> {evaluation.get('hireability_verdict', '-')}", st["body"]
    ))

    # Category scores table
    cats = evaluation.get("category_scores", {})
    if cats:
        story.append(Paragraph("SCORE BREAKDOWN", st["section"]))
        rows = [["Category", "Score"]]
        for k, v in cats.items():
            rows.append([k.replace("_", " ").title(), f"{v}/100"])
        t = Table(rows, colWidths=[110 * mm, 40 * mm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2FF")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DDDDDD")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t)

    # Strengths / improvements
    strengths = evaluation.get("top_3_strengths", [])
    improvements = evaluation.get("top_3_improvement_areas", [])
    if strengths or improvements:
        story.append(Paragraph("KEY TAKEAWAYS", st["section"]))
        for s in strengths:
            story.append(Paragraph(f"&#10003;&nbsp; {s}", st["good"]))
        for i in improvements:
            story.append(Paragraph(f"&#10007;&nbsp; {i}", st["bad"]))

    # Next steps
    steps = evaluation.get("recommended_next_steps", [])
    if steps:
        story.append(Paragraph("RECOMMENDED NEXT STEPS", st["section"]))
        for s in steps:
            story.append(Paragraph(f"&bull;&nbsp; {s}", st["body"]))

    # Per-question feedback
    qs = evaluation.get("per_question_feedback", [])
    if qs:
        story.append(Paragraph("QUESTION-BY-QUESTION FEEDBACK", st["section"]))
        for idx, q in enumerate(qs, 1):
            story.append(Paragraph(f"Q{idx}. {q.get('question', '')}", st["qtitle"]))
            if q.get("answer_summary"):
                story.append(Paragraph(f"<i>Your answer (summary):</i> {q['answer_summary']}", st["body"]))
            if q.get("what_was_good"):
                story.append(Paragraph(f"&#10003;&nbsp; {q['what_was_good']}", st["good"]))
            if q.get("what_to_improve"):
                story.append(Paragraph(f"&#10007;&nbsp; {q['what_to_improve']}", st["bad"]))
            story.append(Spacer(1, 6))

    doc.build(story)
    return buf.getvalue()
