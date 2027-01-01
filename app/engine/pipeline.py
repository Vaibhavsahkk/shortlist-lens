"""Single pure orchestration entry point used by the API and tests."""
from __future__ import annotations

from app.config import APP_VERSION, SCHEMA_VERSION, TAXONOMY_VERSION
from app.engine.claims import extract_claims
from app.engine.jd import parse_jd
from app.engine.match import extract_resume_evidence, match_requirements
from app.engine.questions import generate_questions
from app.engine.summary import build_summary


def analyze(resume_text: str, jd_text: str, resume_format: str) -> dict:
    """Analyze one resume/JD pair deterministically; no I/O or randomness."""
    requirements = parse_jd(jd_text)
    evidence = extract_resume_evidence(resume_text)
    result = match_requirements(requirements, evidence)
    claims = extract_claims(resume_text)
    probes = {req.canonical: req.probe for req in requirements}
    questions = generate_questions(result.gaps, claims, result.matched, probes)
    summary = build_summary(result, questions)
    return {
        "schema_version": SCHEMA_VERSION,
        "app_version": APP_VERSION,
        "score": result.score,
        "band": result.band,
        "ledger": result.ledger,
        "matched": result.matched,
        "gaps": result.gaps,
        "questions": questions,
        "summary": summary,
        "meta": {
            "taxonomy_version": TAXONOMY_VERSION,
            "resume_format": resume_format,
            "resume_char_count": len(resume_text.strip()),
            "jd_char_count": len(jd_text.strip()),
        },
    }
