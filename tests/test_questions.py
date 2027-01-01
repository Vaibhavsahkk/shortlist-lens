from __future__ import annotations

import pytest

from app.engine.claims import Claim, extract_claims
from app.engine.jd import parse_jd
from app.engine.match import extract_resume_evidence, match_requirements
from app.engine.pipeline import analyze
from app.engine.questions import generate_questions
from app.errors import AppError
from app.ingest import extract_resume

ALLOWED_KINDS = {"missing_required", "missing_preferred", "resume_claim"}


def questions_for(resume: str, jd: str) -> list[dict]:
    requirements = parse_jd(jd)
    evidence = extract_resume_evidence(resume)
    result = match_requirements(requirements, evidence)
    probes = {req.canonical: req.probe for req in requirements}
    return generate_questions(result.gaps, extract_claims(resume), result.matched, probes)


def assert_three(questions: list[dict]) -> None:
    assert len(questions) == 3
    assert [q["position"] for q in questions] == [1, 2, 3]
    assert len({q["text"] for q in questions}) == 3
    assert all(q["text"].strip() and q["anchor"].strip() and q["rationale"].strip() for q in questions)
    assert {q["kind"] for q in questions} <= ALLOWED_KINDS


def test_fixture_aisha_questions_target_gap_then_claims(data_dir) -> None:
    text, fmt = extract_resume((data_dir / "resumes" / "aisha_khan_ai_builder.txt").read_bytes(), "aisha_khan_ai_builder.txt")
    jd = (data_dir / "jds" / "jd_ai_solutions_engineer.md").read_text(encoding="utf-8")
    result = analyze(text, jd, fmt)
    qs = result["questions"]
    assert_three(qs)
    assert [q["kind"] for q in qs] == ["missing_preferred", "resume_claim", "resume_claim"]
    assert qs[0]["anchor"] == "Docker"
    claims = extract_claims(text)
    assert qs[1]["anchor"] == claims[0].text[:140].rstrip()
    assert qs[2]["anchor"] == claims[1].text[:140].rstrip()
    assert all(q["provenance"] is None for q in qs[:1])


def test_fixture_rohan_questions_are_all_missing_skills(data_dir) -> None:
    raw = (data_dir / "resumes" / "rohan_verma_fde.pdf").read_bytes()
    text, fmt = extract_resume(raw, "rohan_verma_fde.pdf")
    jd = (data_dir / "jds" / "jd_ai_solutions_engineer.md").read_text(encoding="utf-8")
    qs = analyze(text, jd, fmt)["questions"]
    assert_three(qs)
    assert [(q["kind"], q["anchor"]) for q in qs] == [
        ("missing_required", "Prompt Engineering"),
        ("missing_preferred", "RAG"),
        ("missing_preferred", "AI Agents"),
    ]
    assert all("not evidenced on this resume" in q["rationale"] for q in qs)
    assert "prompt engineering" in qs[0]["text"].lower()
    assert "retrieval-augmented generation" in qs[1]["text"].lower()


def test_fixture_sofia_questions_are_required_gaps(data_dir) -> None:
    text, fmt = extract_resume((data_dir / "resumes" / "sofia_alvarez_backend.txt").read_bytes(), "sofia_alvarez_backend.txt")
    jd = (data_dir / "jds" / "jd_ai_solutions_engineer.md").read_text(encoding="utf-8")
    qs = analyze(text, jd, fmt)["questions"]
    assert_three(qs)
    assert [(q["kind"], q["anchor"]) for q in qs] == [
        ("missing_required", "Python"),
        ("missing_required", "LLMs"),
        ("missing_required", "Prompt Engineering"),
    ]


def test_zero_resume_skills_only_gap_targets() -> None:
    qs = questions_for("I like gardening and reading.", "Required: Python, SQL, REST APIs\nPreferred: Docker")
    assert_three(qs)
    assert all(q["kind"] == "missing_required" for q in qs)
    assert [q["anchor"] for q in qs] == ["Python", "SQL", "REST APIs"]


def test_only_preferred_gaps() -> None:
    qs = questions_for("Built Python automation for reporting.", "Required: Python\nPreferred: Docker, Kubernetes, Git")
    assert_three(qs)
    assert [q["anchor"] for q in qs] == ["Docker", "Kubernetes", "Git"]
    assert all(q["kind"] == "missing_preferred" for q in qs)


def test_one_gap_atom_yields_three_distinct_templates_with_no_other_match() -> None:
    qs = questions_for("I enjoy gardening.", "Required: Python")
    assert_three(qs)
    assert all(q["kind"] == "missing_required" and q["anchor"] == "Python" for q in qs)
    assert any("What small project would you build" in q["text"] for q in qs)
    assert all("You show" not in q["text"] for q in qs)


def test_gap_question_uses_matched_skill_as_supporting_context_only() -> None:
    qs = questions_for("Built Python automation for reporting.", "Required: Python\nPreferred: Docker")
    assert_three(qs)
    gap_questions = [q for q in qs if q["kind"] != "resume_claim"]
    assert len(gap_questions) >= 1
    assert all(q["anchor"] == "Docker" and q["kind"] == "missing_preferred" for q in gap_questions)
    assert any("You show Python on your resume" in q["text"] for q in qs)


def test_zero_gap_with_one_claim_yields_three_claim_questions() -> None:
    resume = "Projects\nBuilt a Python reporting tool that reduced manual checks by 40%."
    qs = questions_for(resume, "Required: Python")
    assert_three(qs)
    assert all(q["kind"] == "resume_claim" for q in qs)
    assert all(q["anchor"] == "Built a Python reporting tool that reduced manual checks by 40%." for q in qs)
    assert all("personally contributed" in q["text"] for q in qs[:1])
    assert all("Built a Python reporting tool" in q["text"] for q in qs)
    assert "Projects section" in qs[0]["rationale"]


def test_zero_gap_with_two_claims_yields_three_unique_claim_questions() -> None:
    resume = """
Projects
Built a Python reporting tool that reduced manual checks by 40%.
Developed SQL checks that caught duplicate invoice records before month-end close.
"""
    qs = questions_for(resume, "Required: Python, SQL")
    assert_three(qs)
    assert all(q["kind"] == "resume_claim" for q in qs)
    assert {q["anchor"] for q in qs} == {
        "Built a Python reporting tool that reduced manual checks by 40%.",
        "Developed SQL checks that caught duplicate invoice records before month-end close.",
    }


def test_zero_gap_with_three_or_more_claims_targets_first_three() -> None:
    resume = """
Projects
Built a Python tool that reduced manual checks by 40%.
Developed SQL checks that caught duplicate invoice records before close.
Created a REST API that saved the support team twelve hours each week.
Implemented Docker packaging that cut deployment setup time to five minutes.
"""
    qs = questions_for(resume, "Required: Python, SQL, REST APIs, Docker")
    assert_three(qs)
    assert all(q["kind"] == "resume_claim" for q in qs)
    anchors = [q["anchor"] for q in qs]
    assert anchors == [
        "Built a Python tool that reduced manual checks by 40%.",
        "Developed SQL checks that caught duplicate invoice records before close.",
        "Created a REST API that saved the support team twelve hours each week.",
    ]
    assert len(set(anchors)) == 3


def test_zero_gap_skills_only_no_claims_returns_honest_error() -> None:
    with pytest.raises(AppError) as caught:
        questions_for("Python, SQL", "Required: Python, SQL")
    assert caught.value.code == "insufficient_evidence_for_questions"
    assert caught.value.status_code == 422
    assert "No questions were generated" in caught.value.message


def test_zero_gap_with_no_eligible_targets_also_through_pipeline() -> None:
    with pytest.raises(AppError) as caught:
        analyze("Python, SQL", "Required: Python, SQL", "txt")
    assert caught.value.code == "insufficient_evidence_for_questions"


def test_colliding_truncated_claim_excerpts_still_three_unique() -> None:
    prefix = (
        "Developed a Python data reconciliation service that compares thousands of client invoice records every night, "
        "flags mismatches across regional ledgers, writes an audit trail for each exception, and sends a digest to "
        "the operations team so they can review and resolve every failed run before the morning handover deadline "
        "without needing any manual exports"
    )
    resume = (
        "Projects\n"
        + prefix + " and reduced review time by 40%.\n"
        + prefix + " and improved accuracy by 25%.\n"
    )
    qs = questions_for(resume, "Required: Python")
    assert_three(qs)
    assert all(q["kind"] == "resume_claim" for q in qs)
    assert all("…" in q["anchor"] for q in qs)


def test_question_order_required_gaps_before_preferred_gaps_before_claims() -> None:
    resume = "Projects\nBuilt a SQL report that reduced manual checks by 40%."
    jd = "Required: Python, SQL\nPreferred: Docker"
    qs = questions_for(resume, jd)
    assert_three(qs)
    assert [(q["kind"], q["anchor"]) for q in qs] == [
        ("missing_required", "Python"),
        ("missing_preferred", "Docker"),
        ("resume_claim", "Built a SQL report that reduced manual checks by 40%."),
    ]


def test_questions_change_with_a_different_resume(data_dir) -> None:
    jd = (data_dir / "jds" / "jd_ai_solutions_engineer.md").read_text(encoding="utf-8")
    a, _ = extract_resume((data_dir / "resumes" / "aisha_khan_ai_builder.txt").read_bytes(), "a.txt")
    s, _ = extract_resume((data_dir / "resumes" / "sofia_alvarez_backend.txt").read_bytes(), "s.txt")
    qa = analyze(a, jd, "txt")["questions"]
    qs = analyze(s, jd, "txt")["questions"]
    assert [q["text"] for q in qa] != [q["text"] for q in qs]
    assert qa[0]["anchor"] != qs[0]["anchor"]


def test_claim_rationale_for_action_line_is_truthful() -> None:
    resume = "SUMMARY\nBuilt a Python tool that reduced manual checks by 40%.\nRequired skills absent intentionally."
    qs = questions_for(resume, "Required: Python, Docker")
    claim_q = next(q for q in qs if q["kind"] == "resume_claim")
    assert claim_q["provenance"] == "action_line"
    assert "achievement line" in claim_q["rationale"]
    assert "Projects section" not in claim_q["rationale"]


def test_matched_skills_are_never_question_targets() -> None:
    resume = "Built a Python and SQL reporting workflow that cut manual checks by 40%."
    qs = questions_for(resume, "Required: Python, SQL, REST APIs")
    assert_three(qs)
    assert qs[0]["kind"] == "missing_required" and qs[0]["anchor"] == "REST APIs"
    assert all(q["kind"] in {"missing_required", "resume_claim"} for q in qs)
    for q in qs:
        if q["kind"] == "resume_claim":
            assert q["anchor"].startswith("Built a Python and SQL reporting workflow")
        else:
            assert q["anchor"] == "REST APIs"
    assert all(q["anchor"] not in {"Python", "SQL"} or q["kind"] == "resume_claim" for q in qs)


def test_question_templates_only_claim_what_is_evidenced() -> None:
    resume = "Projects\nMaintained a Python reporting service that served twelve regional teams."
    qs = questions_for(resume, "Required: Python")
    assert_three(qs)
    assert all("what you personally contributed" in q["text"] or "Your resume mentions" in q["text"] or "You described" in q["text"] or "Your resume includes" in q["text"] for q in qs)
    assert any(q["provenance"] == "projects" for q in qs)
