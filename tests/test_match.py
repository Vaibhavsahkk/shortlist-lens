from __future__ import annotations

import pytest

from app.engine.jd import parse_jd
from app.engine.match import band_for_tenths, extract_resume_evidence, match_requirements
from app.ingest import extract_resume


def run(resume: str, jd: str):
    return match_requirements(parse_jd(jd), extract_resume_evidence(resume))


def test_illustrative_arithmetic_from_plan() -> None:
    resume = "Built Python services with REST APIs and Docker for a client reporting workflow."
    jd = "Required\n- Python\n- SQL\n- REST APIs\nPreferred\n- Docker\n"
    result = run(resume, jd)
    assert result.score == 71.4
    assert result.ledger["earned_weight"] == 2.5
    assert result.ledger["total_weight"] == 3.5
    assert result.band == {"key": "moderate", "label": "Moderate fit"}
    assert [m["skill"] for m in result.matched] == ["Python", "REST APIs", "Docker"]
    assert [g["skill"] for g in result.gaps] == ["SQL"]


def test_half_up_tie_is_not_bankers_rounding() -> None:
    # E=1 half-unit earned (one preferred skill), T=16 half-units total:
    # 7 required (14 half-units) + 2 preferred (2 half-units). 100*1/16=6.25 -> 6.3 half-up.
    jd16 = (
        "Required: Python, SQL, Docker, Git, Linux, Testing, Postman\n"
        "Preferred: GraphQL, Flask"
    )
    result = run("Built a GraphQL endpoint for an internal tool.", jd16)
    assert result.ledger["earned_weight"] == 0.5
    assert result.ledger["total_weight"] == 8.0
    assert result.score == 6.3
    assert result.band == {"key": "low", "label": "Low fit"}


@pytest.mark.parametrize(
    ("tenths", "key", "label"),
    [
        (0, "low", "Low fit"),
        (399, "low", "Low fit"),
        (400, "partial", "Partial fit"),
        (599, "partial", "Partial fit"),
        (600, "moderate", "Moderate fit"),
        (799, "moderate", "Moderate fit"),
        (800, "strong", "Strong fit"),
        (1000, "strong", "Strong fit"),
    ],
)
def test_band_boundaries_on_display_tenths(tenths: int, key: str, label: str) -> None:
    assert band_for_tenths(tenths) == {"key": key, "label": label}


def test_zero_recognised_resume_skills_is_honest_zero_and_all_gaps() -> None:
    result = run("I enjoy planting trees and reading history books.", "Required: Python, SQL\nPreferred: Docker")
    assert result.score == 0.0
    assert result.matched == []
    assert [g["skill"] for g in result.gaps] == ["Python", "SQL", "Docker"]
    assert result.ledger["earned_weight"] == 0.0
    assert result.ledger["total_weight"] == 2.5


def test_full_match_is_100_and_partition_disjoint() -> None:
    result = run("Built Python APIs with SQL and Docker.", "Required: Python, SQL\nPreferred: Docker")
    assert result.score == 100.0
    assert result.gaps == []
    assert {m["skill"] for m in result.matched}.isdisjoint({g["skill"] for g in result.gaps})


def test_preferred_only_jd_has_zero_required_counts() -> None:
    result = run("Built with Docker.", "Preferred: Docker, Kubernetes")
    assert result.ledger["required"] == {"matched": 0, "total": 0}
    assert result.ledger["preferred"] == {"matched": 1, "total": 2}
    assert result.score == 50.0


def test_gap_priority_high_required_medium_preferred() -> None:
    result = run("Python only.", "Required: Python, SQL\nPreferred: Docker")
    assert [(g["skill"], g["probing_priority"]) for g in result.gaps] == [
        ("SQL", "high"),
        ("Docker", "medium"),
    ]


def test_evidence_prefers_experience_over_skills_mention() -> None:
    resume = """
Skills: Python, Docker
Projects
Built a Python service that automated report generation for a client team.
"""
    evidence = extract_resume_evidence(resume)
    assert evidence["Python"].kind == "experience"
    assert "Built a Python service" in evidence["Python"].snippet
    assert evidence["Docker"].kind == "mention"
    assert "Skills: Python, Docker" in evidence["Docker"].snippet


def test_evidence_window_is_truncated_and_contains_alias() -> None:
    resume = (
        "Projects\n"
        + "Collaborated across the delivery team while building a resilient integration for a very large client reporting workflow using "
        + "Docker and SQL "
        + "with extensive handover documentation and careful checks around every nightly reconciliation step for many regional offices."
    )
    evidence = extract_resume_evidence(resume)
    for name in ("Docker", "SQL"):
        snippet = evidence[name].snippet
        assert len(snippet) <= 160
        assert name in snippet
        assert "…" in snippet


def test_short_evidence_snippet_is_verbatim_no_ellipsis() -> None:
    evidence = extract_resume_evidence("Projects\nBuilt Python tools for reporting.")
    assert evidence["Python"].snippet == "Built Python tools for reporting."
    assert "…" not in evidence["Python"].snippet


def test_evidence_kind_for_action_line_outside_claim_section() -> None:
    evidence = extract_resume_evidence("SUMMARY\nBuilt a SQL report that reduced manual checks by 40%.")
    assert evidence["SQL"].kind == "experience"


def test_equals_and_deduplication_on_repeated_skill() -> None:
    result = run("Python, python3, PYTHON", "Required: Python, Python")
    assert result.ledger["total_skills"] == 1
    assert result.score == 100.0


@pytest.mark.parametrize(
    ("resume_file", "expected_score", "expected_band", "expected_matched", "expected_gaps"),
    [
        (
            "aisha_khan_ai_builder.txt",
            93.8,
            "Strong fit",
            ["Python", "REST APIs", "JSON", "SQL", "LLMs", "Prompt Engineering", "RAG", "Git", "AI Agents"],
            ["Docker"],
        ),
        (
            "rohan_verma_fde.pdf",
            75.0,
            "Moderate fit",
            ["Python", "REST APIs", "JSON", "SQL", "LLMs", "Docker", "Git"],
            ["Prompt Engineering", "RAG", "AI Agents"],
        ),
        (
            "sofia_alvarez_backend.txt",
            50.0,
            "Partial fit",
            ["REST APIs", "JSON", "SQL", "Docker", "Git"],
            ["Python", "LLMs", "Prompt Engineering", "RAG", "AI Agents"],
        ),
    ],
)
def test_ai_solutions_fixture_scores_hand_derived(
    data_dir, resume_file, expected_score, expected_band, expected_matched, expected_gaps
) -> None:
    raw = (data_dir / "resumes" / resume_file).read_bytes()
    text, _fmt = extract_resume(raw, resume_file)
    jd = (data_dir / "jds" / "jd_ai_solutions_engineer.md").read_text(encoding="utf-8")
    result = match_requirements(parse_jd(jd), extract_resume_evidence(text))
    assert result.score == expected_score
    assert result.band["label"] == expected_band
    assert [m["skill"] for m in result.matched] == expected_matched
    assert [g["skill"] for g in result.gaps] == expected_gaps
    assert result.ledger["matched_count"] + result.ledger["gap_count"] == 10


@pytest.mark.parametrize(
    ("resume_file", "expected_score", "expected_band", "expected_matched", "expected_gaps"),
    [
        (
            "aisha_khan_ai_builder.txt",
            41.7,
            "Partial fit",
            ["SQL", "Python", "Git"],
            ["ETL", "Data Modeling", "Postman", "Cloud Platforms", "Automation"],
        ),
        (
            "rohan_verma_fde.pdf",
            50.0,
            "Partial fit",
            ["SQL", "Python", "Postman", "Git"],
            ["ETL", "Data Modeling", "Cloud Platforms", "Automation"],
        ),
        (
            "sofia_alvarez_backend.txt",
            25.0,
            "Low fit",
            ["SQL", "Git"],
            ["Python", "ETL", "Data Modeling", "Postman", "Cloud Platforms", "Automation"],
        ),
    ],
)
def test_data_operations_fixture_scores_hand_derived(
    data_dir, resume_file, expected_score, expected_band, expected_matched, expected_gaps
) -> None:
    raw = (data_dir / "resumes" / resume_file).read_bytes()
    text, _fmt = extract_resume(raw, resume_file)
    jd = (data_dir / "jds" / "jd_data_operations_analyst.md").read_text(encoding="utf-8")
    result = match_requirements(parse_jd(jd), extract_resume_evidence(text))
    assert result.score == expected_score
    assert result.band["label"] == expected_band
    assert [m["skill"] for m in result.matched] == expected_matched
    assert [g["skill"] for g in result.gaps] == expected_gaps


@pytest.mark.parametrize(
    ("resume_file", "expected_score", "expected_matched", "expected_gaps"),
    [
        ("aisha_khan_ai_builder.txt", 66.7, ["Python", "SQL", "REST APIs", "Git"], ["Docker", "Linux"]),
        ("rohan_verma_fde.pdf", 100.0, ["Python", "SQL", "REST APIs", "Docker", "Linux", "Git"], []),
        ("sofia_alvarez_backend.txt", 83.3, ["SQL", "REST APIs", "Docker", "Linux", "Git"], ["Python"]),
    ],
)
def test_core_jd_fixture_scores_hand_derived(data_dir, resume_file, expected_score, expected_matched, expected_gaps) -> None:
    raw = (data_dir / "resumes" / resume_file).read_bytes()
    text, _fmt = extract_resume(raw, resume_file)
    jd = (data_dir / "jds" / "jd_unlabelled_core.txt").read_text(encoding="utf-8")
    result = match_requirements(parse_jd(jd), extract_resume_evidence(text))
    assert result.score == expected_score
    assert [m["skill"] for m in result.matched] == expected_matched
    assert [g["skill"] for g in result.gaps] == expected_gaps


def test_stronger_resume_outranks_weaker_for_same_jd(data_dir) -> None:
    jd = (data_dir / "jds" / "jd_ai_solutions_engineer.md").read_text(encoding="utf-8")
    scores = []
    for name in ("sofia_alvarez_backend.txt", "rohan_verma_fde.pdf", "aisha_khan_ai_builder.txt"):
        text, _ = extract_resume((data_dir / "resumes" / name).read_bytes(), name)
        scores.append(match_requirements(parse_jd(jd), extract_resume_evidence(text)).score)
    assert scores == sorted(scores)
    assert len(set(scores)) == 3
