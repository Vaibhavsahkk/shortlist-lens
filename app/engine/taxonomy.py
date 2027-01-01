"""Versioned skill taxonomy and boundary-safe surface matching.

The lexicon is intentionally curated and finite. It powers deterministic,
inspectable screening evidence; it is not a semantic model of proficiency.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import re

TAXONOMY_VERSION = "1.0"


@dataclass(frozen=True)
class SkillSpec:
    id: str
    canonical: str
    category: str
    terms: tuple[str, ...]
    probe: str
    mode: str = "default"


@dataclass(frozen=True)
class SkillHit:
    spec: SkillSpec
    start: int
    end: int
    text: str


SKILLS: tuple[SkillSpec, ...] = (
    # Languages
    SkillSpec("python", "Python", "Languages", ("python", "python3"), "write a small, reliable Python script to transform client data"),
    SkillSpec("javascript", "JavaScript", "Languages", ("javascript", "java script", "ecmascript"), "build an interactive browser interface in JavaScript"),
    SkillSpec("typescript", "TypeScript", "Languages", ("typescript", "type script"), "add types to a JavaScript codebase with TypeScript"),
    SkillSpec("java", "Java", "Languages", ("java",), "trace a slow request in a Java service"),
    SkillSpec("cpp", "C++", "Languages", ("c++", "c plus plus"), "manage memory safely in a C++ component", "cpp"),
    SkillSpec("csharp", "C#", "Languages", ("c#", "c sharp", "csharp"), "build a typed service in C#", "csharp"),
    SkillSpec("go", "Go", "Languages", ("golang", "go programming", "go language", "go developer", "go backend", "go microservices"), "write a concurrent Go service", "contextual_go"),
    SkillSpec("r", "R", "Languages", ("r programming", "r language", "rstudio", "tidyverse", "dplyr", "ggplot2", "ggplot", "r shiny", "cran"), "explore a dataset and chart the result in R", "contextual_r"),
    SkillSpec("c", "C", "Languages", ("c programming", "c language", "c developer"), "implement a small program in C and explain its memory use", "contextual_c"),
    # Web & APIs
    SkillSpec("rest_apis", "REST APIs", "Web & APIs", ("rest api", "rest apis", "restful api", "restful apis", "restful service", "restful services", "rest endpoint", "rest endpoints", "restful web service", "restful web services"), "expose clean REST endpoints with sensible error handling"),
    SkillSpec("json", "JSON", "Web & APIs", ("json", "json documents", "json document"), "shape a request and response as valid JSON"),
    SkillSpec("graphql", "GraphQL", "Web & APIs", ("graphql",), "design a GraphQL query and schema for a client screen"),
    SkillSpec("html", "HTML", "Web & APIs", ("html", "html5"), "build an accessible HTML form"),
    SkillSpec("css", "CSS", "Web & APIs", ("css", "css3"), "style a responsive page with CSS"),
    SkillSpec("fastapi", "FastAPI", "Web & APIs", ("fastapi", "fast api"), "build a typed FastAPI endpoint with request validation"),
    SkillSpec("flask", "Flask", "Web & APIs", ("flask",), "add a route to a small Flask service"),
    SkillSpec("django", "Django", "Web & APIs", ("django",), "model a workflow in Django and expose it through a view"),
    SkillSpec("react", "React", "Web & APIs", ("react", "react.js", "reactjs"), "build a stateful React component"),
    SkillSpec("nodejs", "Node.js", "Web & APIs", ("node.js", "nodejs", "node js"), "build a Node.js service that calls an external API"),
    # Data
    SkillSpec("sql", "SQL", "Data", ("sql", "mysql", "postgresql", "postgres", "sqlite", "t-sql", "pl/sql", "mssql", "ms sql", "oracle sql"), "query a relational database to trace a failed data sync", "sql"),
    SkillSpec("nosql", "NoSQL", "Data", ("nosql", "mongodb", "cassandra", "dynamodb", "redis"), "choose a document or key-value store for an evolving workload"),
    SkillSpec("etl", "ETL", "Data", ("etl", "extract transform load", "extract-transform-load"), "move messy records from two systems into one reliable dataset"),
    SkillSpec("data_modeling", "Data Modeling", "Data", ("data modeling", "data modelling", "dimensional modeling", "dimensional modelling", "schema design", "database design"), "model entities and relationships for a reporting use case"),
    # AI / LLM
    SkillSpec("llms", "LLMs", "AI & LLM", ("llm", "llms", "large language model", "large language models", "generative ai"), "ground an LLM response in a controlled set of facts and test for hallucinations"),
    SkillSpec("prompt_engineering", "Prompt Engineering", "AI & LLM", ("prompt engineering", "prompt design"), "turn a vague instruction into a clear, testable prompt"),
    SkillSpec("rag", "RAG", "AI & LLM", ("rag", "retrieval augmented generation", "retrieval-augmented generation"), "build a retrieval-augmented generation flow with traceable citations"),
    SkillSpec("tool_calling", "Tool Calling", "AI & LLM", ("tool calling", "function calling", "tool use", "tool invocation"), "let a model call a typed function safely and handle a bad argument"),
    SkillSpec("ai_agents", "AI Agents", "AI & LLM", ("ai agent", "ai agents", "autonomous agent", "autonomous agents"), "keep an AI agent on task when a tool returns an unexpected error"),
    SkillSpec("agentic_workflows", "Agentic Workflows", "AI & LLM", ("agentic workflow", "agentic workflows", "agentic flow", "agentic flows", "agentic pipeline", "agentic pipelines"), "orchestrate an agentic workflow with clear checkpoints and a fallback"),
    SkillSpec("langchain", "LangChain", "AI & LLM", ("langchain",), "trace how a LangChain chain passes state between steps"),
    SkillSpec("llamaindex", "LlamaIndex", "AI & LLM", ("llamaindex", "llama index"), "index documents for retrieval with LlamaIndex"),
    SkillSpec("crewai", "CrewAI", "AI & LLM", ("crewai", "crew ai"), "coordinate role-based agents in a CrewAI workflow"),
    SkillSpec("machine_learning", "Machine Learning", "AI & LLM", ("machine learning", "ml"), "frame a small machine learning problem and choose an honest baseline", "ml"),
    SkillSpec("nlp", "NLP", "AI & LLM", ("nlp", "natural language processing"), "extract entities from noisy text with an NLP pipeline"),
    # Engineering & delivery
    SkillSpec("git", "Git", "Engineering & Delivery", ("git",), "recover a bad change on a shared branch using Git"),
    SkillSpec("github", "GitHub", "Engineering & Delivery", ("github", "github.com"), "review a pull request on GitHub and explain the feedback", "github"),
    SkillSpec("docker", "Docker", "Engineering & Delivery", ("docker",), "package an app and its dependencies in a Docker image"),
    SkillSpec("kubernetes", "Kubernetes", "Engineering & Delivery", ("kubernetes", "k8s"), "debug a failing pod in Kubernetes"),
    SkillSpec("ci_cd", "CI/CD", "Engineering & Delivery", ("ci/cd", "cicd", "ci-cd", "continuous integration", "continuous delivery", "continuous deployment", "github action", "github actions", "gitlab ci", "jenkins", "azure pipelines"), "set up a CI/CD pipeline that tests every change before deployment"),
    SkillSpec("linux", "Linux", "Engineering & Delivery", ("linux",), "diagnose a service on Linux using logs and basic commands"),
    SkillSpec("testing", "Testing", "Engineering & Delivery", ("testing", "unit testing", "automated testing", "test automation", "test cases", "test plans", "test-driven development", "tdd", "quality assurance"), "write a focused test that reproduces a bug before fixing it"),
    SkillSpec("debugging", "Debugging", "Engineering & Delivery", ("debugging", "debug", "debugged", "debugger", "troubleshooting", "troubleshoot", "root cause analysis"), "trace a production bug to its root cause without guessing"),
    SkillSpec("postman", "Postman", "Engineering & Delivery", ("postman",), "turn a failed Postman request into a reproducible API test"),
    SkillSpec("cloud_platforms", "Cloud Platforms", "Engineering & Delivery", ("cloud platform", "cloud platforms", "aws", "amazon web services", "azure", "microsoft azure", "gcp", "google cloud", "google cloud platform"), "deploy and monitor a small service on a cloud platform"),
    SkillSpec("automation", "Automation", "Engineering & Delivery", ("automation", "automating", "workflow automation", "process automation", "business process automation"), "automate a repetitive manual handoff and add a check that stops bad data"),
    SkillSpec("system_integration", "System Integration", "Engineering & Delivery", ("system integration", "systems integration", "system integrations", "systems integrations", "api integration", "api integrations", "enterprise integrations", "third-party integration", "third-party integrations"), "connect two client systems and handle retries when one is unavailable"),
)

BY_CANONICAL: dict[str, SkillSpec] = {spec.canonical: spec for spec in SKILLS}
BY_ID: dict[str, SkillSpec] = {spec.id: spec for spec in SKILLS}

assert len(SKILLS) == len(BY_CANONICAL) == len(BY_ID) == 46


def _term_pattern(term: str) -> str:
    parts = [re.escape(piece) for piece in term.split()]
    return r"\s+".join(parts)


def _plain_pattern(term: str, *, ignore_case: bool = True) -> re.Pattern[str]:
    raw = r"(?<![A-Za-z0-9])" + _term_pattern(term) + r"(?![A-Za-z0-9])"
    flags = re.IGNORECASE if ignore_case else 0
    return re.compile(raw, flags)


@lru_cache(maxsize=None)
def _patterns_for(spec: SkillSpec) -> tuple[re.Pattern[str], ...]:
    patterns: list[re.Pattern[str]] = []
    if spec.mode == "cpp":
        for term in spec.terms:
            if term == "c++":
                patterns.append(re.compile(r"(?<![A-Za-z0-9])c\+\+(?![+#A-Za-z])", re.IGNORECASE))
            else:
                patterns.append(_plain_pattern(term))
        return tuple(patterns)
    if spec.mode == "csharp":
        for term in spec.terms:
            if term == "c#":
                patterns.append(re.compile(r"(?<![A-Za-z0-9+#])c#(?![+#A-Za-z])", re.IGNORECASE))
            else:
                patterns.append(_plain_pattern(term))
        return tuple(patterns)
    if spec.mode == "ml":
        patterns.append(_plain_pattern("machine learning"))
        # Deliberately case-sensitive: "ML" is the abbreviation, "ml" is a unit.
        patterns.append(re.compile(r"(?<![A-Za-z0-9])ML(?![A-Za-z0-9])"))
        return tuple(patterns)
    for term in spec.terms:
        patterns.append(_plain_pattern(term))
    return tuple(patterns)


_LIST_LABEL_RE = re.compile(
    r"(?:technical\s+|core\s+|key\s+)?(?:skills|technologies|tools|tech\s+stack|competencies|languages)\b",
    re.IGNORECASE,
)
_CONTEXTUAL_MODES = {"contextual_r", "contextual_go", "contextual_c"}


def _is_skill_label_line(line: str) -> bool:
    """A genuine labelled skills/languages/technologies line.

    Bare uppercase Go/C/R are ambiguous with board games, grades, vitamins and
    ordinary prose. They are only accepted on a line that explicitly labels
    skills/languages/tools, or that also contains unambiguous technical terms.
    """
    stripped = line.strip()
    if not stripped:
        return False
    plain = re.sub(r"^[#*\-\u2022\u25cf\u25aa\u25e6\u00b7\s]+", "", stripped)
    if _LIST_LABEL_RE.search(plain[:60]):
        return True
    return False


def _contextual_list_hits(spec: SkillSpec, text: str) -> list[SkillHit]:
    """Find uppercase short-language tokens only in skills-list-like lines."""
    hits: list[SkillHit] = []
    offset = 0
    if spec.id == "r":
        token = re.compile(r"(?<![A-Za-z0-9_-])R(?![A-Za-z0-9_-])")
    elif spec.id == "go":
        token = re.compile(r"(?<![A-Za-z0-9_-])Go(?![A-Za-z0-9_-])")
    elif spec.id == "c":
        token = re.compile(r"(?<![A-Za-z0-9_+#-])C(?![A-Za-z0-9_+#-])")
    else:
        return hits
    _UNAMBIGUOUS_SPECS = [item for item in SKILLS if item.mode not in _CONTEXTUAL_MODES]
    _SHORT_TOKEN_RES = {
        "r": re.compile(r"(?<![A-Za-z0-9_-])R(?![A-Za-z0-9_-])"),
        "go": re.compile(r"(?<![A-Za-z0-9_-])Go(?![A-Za-z0-9_-])"),
        "c": re.compile(r"(?<![A-Za-z0-9_+#-])C(?![A-Za-z0-9_+#-])"),
    }
    for raw_line in text.split("\n"):
        labelled = _is_skill_label_line(raw_line)
        unambiguous = labelled or any(find_hits(raw_line, other) for other in _UNAMBIGUOUS_SPECS)
        # A phrase like "R and Go" (two different short language names) is
        # also strong evidence of a skills context, while "Chess, Go and poker"
        # or "Vitamin C, oranges" contains only a single ambiguous token.
        short_token_count = sum(len(rx.findall(raw_line)) for rx in _SHORT_TOKEN_RES.values())
        if labelled or unambiguous or short_token_count >= 2:
            for match in token.finditer(raw_line):
                following = raw_line[match.end():]
                preceding = raw_line[:match.start()]
                if spec.id == "r":
                    if re.match(r"\s*&\s*[Dd]\b", following) or re.search(r"[Dd]\s*&\s*$", preceding):
                        continue
                elif spec.id == "go":
                    if re.match(r"\s+(?:to|live|ahead|back|through|with|for|from|beyond|into|over|on|off|by|now)\b", following, re.IGNORECASE):
                        continue
                elif spec.id == "c":
                    if re.match(r"\s+(?:level|suite|section|drive)\b", following, re.IGNORECASE):
                        continue
                hits.append(SkillHit(spec, offset + match.start(), offset + match.end(), match.group(0)))
        offset += len(raw_line) + 1
    return hits


def find_hits(text: str, spec: SkillSpec) -> list[SkillHit]:
    """Return non-overlapping surface hits for one canonical skill."""
    candidates: list[SkillHit] = []
    for pattern in _patterns_for(spec):
        for match in pattern.finditer(text):
            if spec.mode == "github":
                tail = text[match.end():]
                if re.match(r"\s+actions?\b", tail, re.IGNORECASE):
                    continue
            candidates.append(SkillHit(spec, match.start(), match.end(), match.group(0)))
    if spec.mode in {"contextual_r", "contextual_go", "contextual_c"}:
        candidates.extend(_contextual_list_hits(spec, text))
    candidates.sort(key=lambda hit: (hit.start, -(hit.end - hit.start)))
    unique: list[SkillHit] = []
    seen_spans: set[tuple[int, int]] = set()
    for hit in candidates:
        key = (hit.start, hit.end)
        if key not in seen_spans:
            seen_spans.add(key)
            unique.append(hit)
    return unique


def extract_skill_hits(text: str) -> list[SkillHit]:
    """All hits in document order; each canonical skill is returned once."""
    found: list[SkillHit] = []
    for spec in SKILLS:
        hits = find_hits(text, spec)
        if hits:
            found.append(hits[0])
    found.sort(key=lambda hit: (hit.start, hit.end))
    return found


def extract_skills(text: str) -> list[SkillSpec]:
    """Canonical skills evidenced in ``text``, ordered by first appearance."""
    return [hit.spec for hit in extract_skill_hits(text)]


def get_spec(canonical: str) -> SkillSpec:
    return BY_CANONICAL[canonical]
