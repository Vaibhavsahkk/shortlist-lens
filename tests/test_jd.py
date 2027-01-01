from __future__ import annotations

import pytest

from app.engine.jd import parse_jd
from app.errors import AppError


def labels(text: str) -> list[tuple[str, str]]:
    return [(req.canonical, req.requirement) for req in parse_jd(text)]


def test_empty_jd_rejected() -> None:
    with pytest.raises(AppError) as caught:
        parse_jd("  \n\t \n")
    assert caught.value.code == "empty_jd"
    assert caught.value.field == "jd"


def test_jd_too_long_rejected() -> None:
    with pytest.raises(AppError) as caught:
        parse_jd("Python " + "x" * 20_001)
    assert caught.value.code == "jd_too_long"
    assert caught.value.status_code == 413


def test_jd_with_no_recognised_skills_is_not_scored_as_zero() -> None:
    with pytest.raises(AppError) as caught:
        parse_jd("We need a warm, curious teammate who enjoys solving puzzles with clients.")
    assert caught.value.code == "no_skills_in_jd"
    assert caught.value.status_code == 422


@pytest.mark.parametrize(
    ("jd", "expected"),
    [
        ("Required Skills: Python, SQL", [("Python", "required"), ("SQL", "required")]),
        ("Preferred: Docker, Kubernetes", [("Docker", "preferred"), ("Kubernetes", "preferred")]),
        ("Requirements: Python and REST APIs", [("Python", "required"), ("REST APIs", "required")]),
        ("Python is required and SQL is preferred.", [("Python", "required"), ("SQL", "preferred")]),
        ("Python required, Docker preferred", [("Python", "required"), ("Docker", "preferred")]),
        ("Python and SQL are required.", [("Python", "required"), ("SQL", "required")]),
        ("Experience with Python, SQL, and Docker is required.", [("Python", "required"), ("SQL", "required"), ("Docker", "required")]),
        ("Python, SQL, and Docker are preferred.", [("Python", "preferred"), ("SQL", "preferred"), ("Docker", "preferred")]),
        ("Python and SQL are required, while Docker is preferred.", [("Python", "required"), ("SQL", "required"), ("Docker", "preferred")]),
        ("Python is preferred or SQL is required.", [("Python", "preferred"), ("SQL", "required")]),
        ("Must have: Python and REST APIs", [("Python", "required"), ("REST APIs", "required")]),
        ("Nice to have: Docker and Kubernetes", [("Docker", "preferred"), ("Kubernetes", "preferred")]),
        ("Good to have Docker, Kubernetes", [("Docker", "preferred"), ("Kubernetes", "preferred")]),
        ("Bonus: GraphQL", [("GraphQL", "preferred")]),
        ("A plus: Postman", [("Postman", "preferred")]),
        ("Desired qualifications: AWS", [("Cloud Platforms", "preferred")]),
    ],
)
def test_jd_label_grammar_table(jd: str, expected: list[tuple[str, str]]) -> None:
    assert labels(jd) == expected


def test_trailing_cue_scopes_over_early_coordinated_item() -> None:
    # Regression for B4-R: Python must be Required, not uncued Core.
    result = parse_jd("Python and SQL are required.")
    assert [(req.canonical, req.requirement) for req in result] == [
        ("Python", "required"),
        ("SQL", "required"),
    ]


def test_explicit_required_heading_wins_over_inline_preferred() -> None:
    jd = """
Required
- Python or JavaScript preferred
- SQL
Preferred
- Docker
"""
    assert labels(jd) == [
        ("Python", "required"),
        ("JavaScript", "required"),
        ("SQL", "required"),
        ("Docker", "preferred"),
    ]


def test_heading_with_remainder_and_following_lines() -> None:
    jd = """
Required Skills: Python, SQL
- REST APIs
Preferred Skills: Docker, Kubernetes
- Git
"""
    assert labels(jd) == [
        ("Python", "required"),
        ("SQL", "required"),
        ("REST APIs", "required"),
        ("Docker", "preferred"),
        ("Kubernetes", "preferred"),
        ("Git", "preferred"),
    ]


def test_markdown_headings_are_recognised() -> None:
    jd = """
## Requirements
- Python
### Nice to have
- Docker
## Responsibilities
- Write clear documentation
"""
    assert labels(jd) == [("Python", "required"), ("Docker", "preferred")]


def test_neutral_heading_resets_explicit_state_to_core() -> None:
    jd = """
Preferred
- Docker
About the role
We work with Python every day.
"""
    # Docker explicit Preferred; Python raw Core. No explicit Required exists,
    # so Core Python is promoted to Required.
    assert labels(jd) == [("Docker", "preferred"), ("Python", "required")]


def test_only_preferred_labelled_plus_core_promotes_core_to_required() -> None:
    jd = """
About us
Our teams use Python and SQL.
Preferred qualifications:
- Docker
- Git
"""
    assert labels(jd) == [
        ("Python", "required"),
        ("SQL", "required"),
        ("Docker", "preferred"),
        ("Git", "preferred"),
    ]


def test_only_core_all_promoted_required() -> None:
    jd = "We use Python, SQL and Docker in a friendly team."
    assert labels(jd) == [
        ("Python", "required"),
        ("SQL", "required"),
        ("Docker", "required"),
    ]


def test_explicit_required_exists_core_outside_is_ignored() -> None:
    jd = """
About us
Our platform is written in Go and Rust.
Required
- Python
- SQL
Preferred
- Docker
"""
    assert labels(jd) == [
        ("Python", "required"),
        ("SQL", "required"),
        ("Docker", "preferred"),
    ]


def test_required_wins_over_preferred_for_same_skill() -> None:
    jd = """
Preferred
- Docker
Required
- Docker
- Python
"""
    assert labels(jd) == [("Docker", "required"), ("Python", "required")]


def test_promoted_core_wins_over_preferred_for_same_skill() -> None:
    jd = """
Preferred
- Docker
About the team
We run Docker everywhere.
"""
    assert labels(jd) == [("Docker", "required")]


def test_output_order_is_first_jd_appearance() -> None:
    jd = """
About us
We value SQL highly.
Required
- Python
- SQL
- Docker
"""
    # SQL was seen first in the preamble Core text, so it keeps first position
    # even though its winning label comes from the explicit Required section.
    assert labels(jd) == [("SQL", "required"), ("Python", "required"), ("Docker", "required")]


def test_skill_bullet_containing_cue_word_is_not_mistaken_for_heading() -> None:
    jd = "Required\n- Python as required for data work\n- SQL\n"
    assert labels(jd) == [("Python", "required"), ("SQL", "required")]


def test_soft_skill_bullets_do_not_reset_required_state() -> None:
    jd = """
Required
- Python
- Excellent written and verbal communication skills
- A curious, collaborative approach to problem solving
- SQL
- Docker
Preferred
- Kubernetes
"""
    assert labels(jd) == [
        ("Python", "required"),
        ("SQL", "required"),
        ("Docker", "required"),
        ("Kubernetes", "preferred"),
    ]


def test_unbulleted_soft_line_is_not_treated_as_heading() -> None:
    jd = """
Required
- Python
Strong communication skills
SQL
"""
    assert labels(jd) == [("Python", "required"), ("SQL", "required")]


def test_colon_heading_still_resets_state() -> None:
    jd = """
Required
- Python
Responsibilities:
- Build data tools with SQL
"""
    # SQL is in Core after the heading; with an explicit Required skill already
    # present and no explicit Preferred, the truth table says Core is ignored.
    assert labels(jd) == [("Python", "required")]


@pytest.mark.parametrize(
    "heading",
    [
        "What you'll bring",
        "What you'll bring to the role",
        "What you'll bring to the team",
        "What you bring to the table",
        "What we're looking for",
        "What we're really looking for",
        "What we need from you",
        "Qualifications",
        "Your profile",
        "Your qualifications",
        "Your skills and experience",
        "Your experience and skills",
        "Who you are",
        "Who you'll work with",
        "Who you'll be working with",
        "Location: Remote",
        "Job Location: Austin (GitHub office)",
        "Base location: Austin",
        "Hiring location: Austin",
        "Work Location: Remote",
        "Skills",
        "What you'll be working on",
        "What you will be working on",
        "What you'll actually be doing",
        "What you'll actually do",
        "What you need to succeed",
        "What you will need",
        "Day-to-day responsibilities",
        "The ideal candidate",
        "The ideal candidate has",
        "Ideal candidate",
        "We're looking for",
        "We are looking for",
        "You have",
        "You'll have",
        "You bring",
        "You might be a good fit if",
        "You'd be a great fit if",
        "What makes a great fit here",
    ],
)
def test_common_neutral_headings_reset_preferred_state(heading: str) -> None:
    # Verifier finding D1: these title-like headings are content boundaries,
    # not more Preferred bullets. No explicit Required exists, so Core Python
    # and SQL are promoted to Required.
    jd = f"Preferred: Docker\n{heading}\n- Python\n- SQL"
    assert labels(jd) == [("Docker", "preferred"), ("Python", "required"), ("SQL", "required")]


def test_location_heading_with_parenthetical_github_does_not_become_requirement() -> None:
    jd = "Required\n- Python\nLocation: Austin, Texas (our GitHub office)\n"
    assert labels(jd) == [("Python", "required")]


def test_soft_skill_after_neutral_heading_is_content_not_another_heading() -> None:
    jd = "Preferred: Docker\nQualifications\n- Excellent communication skills\n- Python\n- SQL\n"
    assert labels(jd) == [("Docker", "preferred"), ("Python", "required"), ("SQL", "required")]


def test_unbulleted_soft_skill_lines_inside_explicit_sections_stay_content() -> None:
    preferred = "Preferred\n- Docker\nExcellent communication skills\nStrong communication skills\n- Python"
    assert labels(preferred) == [("Docker", "preferred"), ("Python", "preferred")]
    required = "Required\n- Docker\nStrong communication skills\n- Python"
    assert labels(required) == [("Docker", "required"), ("Python", "required")]


@pytest.mark.parametrize(
    ("jd", "expected"),
    [
        ("Preferred\n- Docker\n- Requirements analysis and stakeholder communication\n- Python", [("Docker", "preferred"), ("Python", "preferred")]),
        ("Preferred\n- Docker\n- Requirements gathering and documentation\n- Python", [("Docker", "preferred"), ("Python", "preferred")]),
        ("Preferred\n- Docker\n- Requirements engineering\n- Python", [("Docker", "preferred"), ("Python", "preferred")]),
        ("Preferred\n- Docker\n- Requirement analysis\n- Python", [("Docker", "preferred"), ("Python", "preferred")]),
        ("Preferred\n- Docker\n- Requirements analysis, Python and SQL\n- Docker", [("Docker", "preferred"), ("Python", "preferred"), ("SQL", "preferred")]),
        ("Requirements gathering is a plus\nDocker preferred", [("Docker", "preferred")]),
    ],
)
def test_requirements_noun_phrases_are_not_mistaken_for_required_labels(jd: str, expected) -> None:
    # Recheck regression N1: the D3 fix must not turn soft-skill bullets into
    # Required headings.
    assert labels(jd) == expected


def test_semicolon_without_following_space_still_splits_clauses() -> None:
    # Verifier finding D2.
    assert labels("Python required;SQL preferred.") == [("Python", "required"), ("SQL", "preferred")]
    assert labels("Python required;SQL preferred. Docker is a plus.") == [
        ("Python", "required"),
        ("SQL", "preferred"),
        ("Docker", "preferred"),
    ]


@pytest.mark.parametrize(
    ("jd", "expected"),
    [
        ("Requirements Python\nPreferred: Docker\nRequired: SQL", [("Python", "required"), ("Docker", "preferred"), ("SQL", "required")]),
        ("Required: Git\nPreferred: Docker\nRequirements & Qualifications:\n- Python", [("Git", "required"), ("Docker", "preferred"), ("Python", "required")]),
        ("Required: Git\nPreferred: Docker\nRequirements (must have):\n- Python", [("Git", "required"), ("Docker", "preferred"), ("Python", "required")]),
    ],
)
def test_requirements_label_accepts_direct_content_and_qualifiers(jd: str, expected) -> None:
    # Verifier finding D3.
    assert labels(jd) == expected


def test_duplicate_mentions_count_once() -> None:
    jd = "Required\n- Python\n- python3\nPreferred\n- Python\n"
    assert labels(jd) == [("Python", "required")]


def test_fixture_jds_have_hand_expected_labels(data_dir) -> None:
    ai = parse_jd((data_dir / "jds" / "jd_ai_solutions_engineer.md").read_text(encoding="utf-8"))
    assert [(r.canonical, r.requirement) for r in ai] == [
        ("Python", "required"),
        ("REST APIs", "required"),
        ("JSON", "required"),
        ("SQL", "required"),
        ("LLMs", "required"),
        ("Prompt Engineering", "required"),
        ("RAG", "preferred"),
        ("Docker", "preferred"),
        ("Git", "preferred"),
        ("AI Agents", "preferred"),
    ]
    core = parse_jd((data_dir / "jds" / "jd_unlabelled_core.txt").read_text(encoding="utf-8"))
    assert [(r.canonical, r.requirement) for r in core] == [
        ("Python", "required"),
        ("SQL", "required"),
        ("REST APIs", "required"),
        ("Docker", "required"),
        ("Linux", "required"),
        ("Git", "required"),
    ]
