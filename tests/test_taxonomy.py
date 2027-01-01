from __future__ import annotations

import pytest

from app.engine.taxonomy import BY_CANONICAL, SKILLS, extract_skills, find_hits


def canon(text: str) -> list[str]:
    return [spec.canonical for spec in extract_skills(text)]


def test_taxonomy_has_46_unique_entries() -> None:
    assert len(SKILLS) == 46
    assert len(BY_CANONICAL) == 46
    assert len({spec.id for spec in SKILLS}) == 46
    assert all(spec.probe and spec.category for spec in SKILLS)


@pytest.mark.parametrize("canonical", [spec.canonical for spec in SKILLS])
def test_every_canonical_name_matches_itself(canonical: str) -> None:
    # The canonical surface form itself must be a match term.
    # Go/R/C are deliberately contextual or skills-list-only to avoid false labels.
    sample = f"Skills: {canonical}" if canonical in {"Go", "R", "C"} else f"Evidence: {canonical}."
    assert canonical in canon(sample)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Python and python3", ["Python"]),
        ("JavaScript, TypeScript and ECMAScript", ["JavaScript", "TypeScript"]),
        ("Java", ["Java"]),
        ("C++17 component", ["C++"]),
        ("C# service", ["C#"]),
        ("Golang backend", ["Go"]),
        ("Go developer", ["Go"]),
        ("R programming with tidyverse", ["R"]),
        ("RStudio and ggplot2", ["R"]),
        ("C programming language", ["C"]),
        ("REST APIs", ["REST APIs"]),
        ("RESTful service endpoints", ["REST APIs"]),
        ("JSON payload", ["JSON"]),
        ("GraphQL schema", ["GraphQL"]),
        ("HTML5 and CSS3", ["HTML", "CSS"]),
        ("FastAPI and Fast API", ["FastAPI"]),
        ("Flask route", ["Flask"]),
        ("Django view", ["Django"]),
        ("React.js component", ["React"]),
        ("Node.js and NodeJS", ["Node.js"]),
        ("SQL queries", ["SQL"]),
        ("LLM and LLMs", ["LLMs"]),
        ("large language model", ["LLMs"]),
        ("generative AI", ["LLMs"]),
        ("prompt engineering", ["Prompt Engineering"]),
        ("retrieval-augmented generation", ["RAG"]),
        ("RAG pipeline", ["RAG"]),
        ("function calling", ["Tool Calling"]),
        ("AI agent", ["AI Agents"]),
        ("agentic flows", ["Agentic Workflows"]),
        ("LangChain", ["LangChain"]),
        ("LlamaIndex", ["LlamaIndex"]),
        ("CrewAI", ["CrewAI"]),
        ("machine learning", ["Machine Learning"]),
        ("NLP pipeline", ["NLP"]),
        ("natural language processing", ["NLP"]),
        ("Git branch", ["Git"]),
        ("Docker image", ["Docker"]),
        ("Kubernetes and k8s", ["Kubernetes"]),
        ("continuous integration", ["CI/CD"]),
        ("Linux shell", ["Linux"]),
        ("unit testing", ["Testing"]),
        ("root cause analysis", ["Debugging"]),
        ("Postman collection", ["Postman"]),
        ("AWS and Azure", ["Cloud Platforms"]),
        ("workflow automation", ["Automation"]),
        ("system integration", ["System Integration"]),
        ("API integrations", ["System Integration"]),
        ("NoSQL and MongoDB", ["NoSQL"]),
        ("MySQL and PostgreSQL", ["SQL"]),
        ("ETL pipeline", ["ETL"]),
        ("data modeling", ["Data Modeling"]),
    ],
)
def test_positive_surface_forms(text: str, expected: list[str]) -> None:
    assert canon(text) == expected


@pytest.mark.parametrize(
    ("text", "forbidden"),
    [
        ("JavaScript and TypeScript", "Java"),
        ("NoSQL databases", "SQL"),
        ("R&D team", "R"),
        ("plan r for tomorrow", "R"),
        ("go to the dashboard", "Go"),
        ("Go live tomorrow", "Go"),
        ("Objective-C libraries", "C"),
        ("C++ code", "C"),
        ("C# code", "C"),
        ("HTML email template", "Machine Learning"),
        ("ml of solution", "Machine Learning"),
        ("GitHub Actions workflow", "GitHub"),
        ("Actions alone", "CI/CD"),
        ("reactive programming", "React"),
        ("natural language", "NLP"),
        ("Nodes in a graph", "Node.js"),
        ("Restaurant bookings", "REST APIs"),
        ("JSON lines", "Java"),
    ],
)
def test_negative_and_boundary_cases(text: str, forbidden: str) -> None:
    assert forbidden not in canon(text)


def test_sql_is_not_emitted_inside_nosql() -> None:
    hits = find_hits("NoSQL databases with MongoDB", BY_CANONICAL["SQL"])
    assert hits == []
    assert canon("NoSQL databases with MongoDB") == ["NoSQL"]


def test_sql_relational_engine_aliases_are_deliberate_and_deduplicated() -> None:
    assert canon("PostgreSQL") == ["SQL"]
    assert canon("MySQL") == ["SQL"]
    assert canon("SQL and MySQL and PostgreSQL") == ["SQL"]


def test_github_actions_exclusion_and_standalone_github() -> None:
    assert canon("GitHub Actions") == ["CI/CD"]
    assert canon("GitHub") == ["GitHub"]
    assert canon("Actions") == []
    assert canon("GitHub Actions plus a separate GitHub repository") == ["CI/CD", "GitHub"]


def test_dotnet_does_not_imply_csharp() -> None:
    assert canon(".NET developer") == []
    assert canon("C# developer on .NET") == ["C#"]


def test_java_is_not_javascript_or_typescript() -> None:
    assert canon("JavaScript and TypeScript") == ["JavaScript", "TypeScript"]
    assert canon("Java services") == ["Java"]


def test_contextual_short_names_in_a_real_skills_list() -> None:
    assert canon("Skills: Python, R, Go, C, SQL") == ["Python", "R", "Go", "C", "SQL"]
    assert canon("Built data pipelines in R and Go") == ["R", "Go"]


@pytest.mark.parametrize(
    ("text", "forbidden"),
    [
        ("Go-getter, team player", "Go"),
        ("A self-starter and Go-getter", "Go"),
        ("Skills: Go-getter, team player", "Go"),
        ("Interests: Chess, Go and poker", "Go"),
        ("Chess, Go and poker", "Go"),
        ("Vitamin C, oranges", "C"),
        ("Vitamin C and citrus fruit", "C"),
        ("R&D, engineering and design", "R"),
    ],
)
def test_contextual_short_names_do_not_fire_on_ambiguous_prose(text: str, forbidden: str) -> None:
    # Verifier finding D4: board games, personality phrases, vitamins and R&D
    # are not evidence of Go/C/R skills.
    assert forbidden not in canon(text)


def test_contextual_short_names_still_recognised_with_unambiguous_tech_or_lists() -> None:
    assert canon("C, C++, C# and Objective-C") == ["C", "C++", "C#"]
    assert canon("Python and R") == ["Python", "R"]
    assert canon("Skills: Go") == ["Go"]
    assert canon("Skills: C") == ["C"]
    assert canon("Skills: R") == ["R"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("GitHub repository", ["GitHub"]),
        ("GitHub Actions", ["CI/CD"]),
        ("Git and GitHub", ["Git", "GitHub"]),
        ("Jenkins and GitLab CI", ["CI/CD"]),
        ("CI/CD", ["CI/CD"]),
        ("CICD", ["CI/CD"]),
    ],
)
def test_ci_and_github_matrix(text: str, expected: list[str]) -> None:
    assert canon(text) == expected


def test_each_canonical_appears_once_even_if_mentioned_many_times() -> None:
    result = canon("Python python3 PYTHON; Python.")
    assert result == ["Python"]


def test_hits_are_in_first_appearance_order() -> None:
    assert canon("Docker with Python and SQL") == ["Docker", "Python", "SQL"]


def test_csharp_and_cpp_custom_boundaries() -> None:
    assert canon("C#12, C++20, C++ and C#") == ["C#", "C++"]


def test_keywords_inside_larger_words_do_not_match() -> None:
    assert canon("digitalization, legality, legible") == []
    assert canon("microservice") == []


def test_probe_phrases_are_populated() -> None:
    for spec in SKILLS:
        assert isinstance(spec.probe, str) and len(spec.probe) > 12
        assert not spec.probe.endswith(".")
