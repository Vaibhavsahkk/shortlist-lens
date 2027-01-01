"""Deterministically create Shortlist Lens' original, fictional test data.

Run from the project root:  python scripts/make_fixtures.py
All people, employers, projects, metrics and contact details are invented for
this exercise. Email addresses use the reserved example.com domain.
"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import sys

import fitz
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DATA = ROOT / "test_data"
RESUMES = DATA / "resumes"
JDS = DATA / "jds"
EDGE = DATA / "edge"


def write(path: Path, content: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, str):
        path.write_text(content.replace("\r\n", "\n").strip() + "\n", encoding="utf-8", newline="\n")
    else:
        path.write_bytes(content)


AISHA = """AISHA KHAN
aisha.khan@example.com | +91 90000 00001 | Bengaluru, India | github.com/example-aisha

PROFESSIONAL SUMMARY
Early-career software builder focused on practical AI workflows and clear developer documentation.
Built a practical AI workflow in Python that saved a student club six hours of manual policy lookup each week.
Created reusable evaluation checklists for LLM responses and presented findings to 60 peers.

TECHNICAL SKILLS
Python, REST APIs, JSON, SQL, Git, LLMs, Prompt Engineering, RAG, AI Agents, GitHub Actions

SELECTED PROJECTS
Built a RAG assistant in Python for an internal policy handbook, grounding LLM answers with citations and cutting research time by 35%.
Implemented prompt engineering and structured JSON outputs for an LLM support assistant, cutting unsupported answers by 30%.
Developed REST APIs in FastAPI backed by SQL, and documented Git workflows for a four-person project team.
Prototyped an AI agent that calls a mock HR ticket API using tool calling, and presented failure cases at a college demo.

EDUCATION
B.Tech in Computer Science and Engineering, Kaveri Institute of Technology, Bengaluru | 2021 - 2025
Coursework: data structures, databases, operating systems, and software engineering.
"""

SOFIA = """SOFIA ALVAREZ
sofia.alvarez@example.com | +91 90000 00003 | Pune, India

PROFESSIONAL SUMMARY
Backend engineer who enjoys debugging production services and making integrations dependable.
Maintains clear runbooks and collaborates closely with support teams during client releases.

TECHNICAL SKILLS
Java, Spring Boot, REST APIs, JSON, SQL, PostgreSQL, Docker, Git, Linux, JUnit

WORK EXPERIENCE
Software Engineer, Cedar and Byte Solutions (fictional), Pune | Jul 2023 - Present
Developed Java services that expose REST APIs and exchange JSON payloads with partner systems.
Designed normalized PostgreSQL schemas and tuned SQL queries for month-end reporting.
Containerised backend services with Docker for repeatable staging and production releases.
Maintained Git branching conventions and reviewed pull requests for a six-person team.
Troubleshot Linux service failures with application logs and thread dumps.

EDUCATION
B.E. in Information Technology, Western Ghats Institute of Technology (fictional), Pune | 2019 - 2023
Coursework: operating systems, computer networks, database management, and distributed systems.
"""


ROHAN_SECTIONS = [
    ("summary", [
        "Customer-facing software engineer with two years of experience supporting finance teams.",
        "Enjoys tracing messy production incidents and turning the fix into clear team documentation.",
    ]),
    ("skills", [
        "Python, REST APIs, JSON, SQL, PostgreSQL, Docker, Git, GitHub, Postman, Linux",
    ]),
    ("experience", [
        "Application Support Engineer, NimbusLedger Labs (fictional), Pune | Jun 2024 - Present",
        "Built Python scripts over PostgreSQL and a client ERP, resolving 90% of mismatches without manual review.",
        "Integrated JSON REST APIs from three vendor systems into a nightly job, documenting retries for support.",
        "Built a small diagnostic tool and packaged it with Docker for repeatable client deployments.",
        "Debugged a production data sync issue using SQL queries and logs, tracing a timezone mismatch.",
        "Evaluated an LLM-based support assistant and documented hallucination examples for the product team.",
        "Mentored two new analysts on Git workflows and clear client handover notes.",
    ]),
    ("projects", [
        "Built a Postman collection that replays failed REST API calls, cutting triage time from 20 to 5 minutes.",
        "Wrote SQL checks for a nightly data reconciliation report and documented each failure state.",
    ]),
    ("education", [
        "B.E. in Computer Science, Kaveri Institute of Technology, Bengaluru | 2020 - 2024",
        "Coursework: databases, operating systems, computer networks, and software engineering.",
    ]),
]


def _styles():
    base = getSampleStyleSheet()
    return {
        "name": ParagraphStyle("Name", parent=base["Title"], fontName="Helvetica-Bold", fontSize=20, leading=23, spaceAfter=4, alignment=0),
        "contact": ParagraphStyle("Contact", parent=base["Normal"], fontName="Helvetica", fontSize=9, leading=12, textColor="#444444", spaceAfter=10),
        "section": ParagraphStyle("Section", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=10.5, leading=13, spaceBefore=8, spaceAfter=4, textColor="#0F5C55"),
        "body": ParagraphStyle("Body", parent=base["Normal"], fontName="Helvetica", fontSize=9.6, leading=13.3, spaceAfter=2.5),
    }


def rohan_pdf_bytes() -> bytes:
    buf = BytesIO()
    styles = _styles()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        rightMargin=0.72 * inch,
        leftMargin=0.72 * inch,
        topMargin=0.62 * inch,
        bottomMargin=0.62 * inch,
        title="Rohan Verma - Synthetic Test Resume",
        author="Shortlist Lens synthetic fixtures",
        subject="Fictional resume created for a take-home assignment",
    )
    story = [
        Paragraph("ROHAN VERMA", styles["name"]),
        Paragraph("rohan.verma@example.com | +91 90000 00002 | Pune, India | linkedin.com/in/example-rohan", styles["contact"]),
    ]
    for key, lines in ROHAN_SECTIONS:
        if key == "projects":
            story.append(PageBreak())
        title = {
            "summary": "PROFESSIONAL SUMMARY",
            "skills": "TECHNICAL SKILLS",
            "experience": "WORK EXPERIENCE",
            "projects": "SELECTED PROJECTS",
            "education": "EDUCATION",
        }[key]
        story.append(Paragraph(title, styles["section"]))
        if key in {"summary", "skills"}:
            for line in lines:
                story.append(Paragraph(line.replace("&", "&amp;"), styles["body"]))
        elif key in {"experience", "projects"}:
            for index, line in enumerate(lines):
                style = styles["body"]
                if key == "experience" and index == 0:
                    story.append(Paragraph("<b>" + line.replace("&", "&amp;") + "</b>", style))
                else:
                    story.append(Paragraph("- " + line.replace("&", "&amp;"), style))
        else:
            for line in lines:
                story.append(Paragraph(line.replace("&", "&amp;"), styles["body"]))
    doc.build(story)
    return buf.getvalue()


def scanned_pdf_bytes() -> bytes:
    """A genuine image-only PDF: render a synthetic page to pixels, embed it."""
    source = fitz.open(stream=rohan_pdf_bytes(), filetype="pdf")
    pixmap = source[0].get_pixmap(dpi=112, colorspace=fitz.csGRAY, alpha=False)
    png = pixmap.tobytes("png")
    source.close()
    out = fitz.open()
    page = out.new_page(width=612, height=792)
    page.insert_image(page.rect, stream=png)
    data = out.tobytes(garbage=3, deflate=True)
    out.close()
    return data


def encrypted_pdf_bytes() -> bytes:
    plain = fitz.open()
    page = plain.new_page(width=595, height=842)
    page.insert_text((72, 100), "CONFIDENTIAL SYNTHETIC RESUME", fontsize=16)
    page.insert_text((72, 128), "This fictional test fixture is intentionally password-protected.", fontsize=10)
    data = plain.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="synthetic-test", owner_pw="synthetic-owner")
    plain.close()
    return data


def corrupt_pdf_bytes() -> bytes:
    valid = rohan_pdf_bytes()
    # Keep the PDF signature and some leading objects, then cut before the
    # cross-reference table and trailer. MuPDF must report a parse failure.
    return valid[: int(len(valid) * 0.28)] + b"\n%%TRUNCATED SYNTHETIC FIXTURE\n"


def main() -> None:
    for directory in (RESUMES, JDS, EDGE):
        directory.mkdir(parents=True, exist_ok=True)

    write(RESUMES / "aisha_khan_ai_builder.txt", AISHA)
    write(RESUMES / "sofia_alvarez_backend.txt", SOFIA)
    rohan = rohan_pdf_bytes()
    write(RESUMES / "rohan_verma_fde.pdf", rohan)

    write(
        JDS / "jd_ai_solutions_engineer.md",
        """# Associate AI Solutions Engineer (Graduate) - fictional test JD

About the role
You will help our forward-deployed team turn client requirements into small, reliable AI workflows. You will work with client data, prototype quickly, and explain your decisions clearly to non-technical stakeholders.

What you will do
- Partner with delivery leads to understand a client workflow before proposing a solution.
- Build and test reusable AI components that another engineer can pick up and extend.
- Document known limitations and hand over a working demo.

Required skills
- Python
- REST APIs
- JSON
- SQL
- LLMs
- Prompt Engineering

Preferred skills
- RAG
- Docker
- Git
- AI Agents
""",
    )
    write(
        JDS / "jd_data_operations_analyst.md",
        """# Data Operations Analyst (HR Technology) - fictional test JD

About the team
Our people operations team is improving how recruiting data is cleaned, reconciled, and shared with regional coordinators. The team values careful checks and plain-language documentation.

What you will do
- Turn messy people data into clean, reliable reporting tables for recruiters.
- Partner with analysts to document how records move between teams and why it matters.
- Explain recurring data problems to non-technical stakeholders without blame.

Required qualifications:
- SQL
- Python
- ETL
- Data Modeling

Preferred qualifications:
- Postman
- Cloud Platforms
- Automation
- Git
""",
    )
    write(
        JDS / "jd_unlabelled_core.txt",
        """We are looking for a backend builder to join our small tools team. You will work with Python, SQL and REST APIs to connect internal systems. Experience with Docker or Linux is welcome, and you will write clear Git-based handovers for client teams. The role sits with our delivery group and includes direct conversations with support leads.
""",
    )

    write(EDGE / "empty_resume.txt", b"")
    write(EDGE / "whitespace_resume.txt", "   \n\t\r\n  \n")
    write(EDGE / "scanned_resume.pdf", scanned_pdf_bytes())
    write(EDGE / "corrupt_resume.pdf", corrupt_pdf_bytes())
    write(EDGE / "masqueraded.pdf", "This is plain text with a .pdf filename, not a real PDF document.\n")
    write(EDGE / "encrypted_resume.pdf", encrypted_pdf_bytes())
    write(EDGE / "binary_resume.txt", b"\x00\x01\x02\x03\xff\xfe\x00binary\x00payload\x00\x07\x08")
    write(EDGE / "not_a_resume.docx", "This is a benign wrong-extension fixture, not a resume.\n")
    print("Fixtures generated under", DATA)


if __name__ == "__main__":
    main()
