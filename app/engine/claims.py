"""Resume structure, verbatim project/experience claims, and provenance."""
from __future__ import annotations

from dataclasses import dataclass
import re

from app.config import MAX_CLAIMS, MAX_CLAIM_LENGTH, MIN_CLAIM_LENGTH
from app.engine.taxonomy import extract_skill_hits
from app.engine.text import (
    clean_markup_line,
    collapse_ws,
    nfkc,
    normalize_newlines,
    sanitize_inline,
    truncate_at_words,
)

CLAIM_SECTIONS = {"projects", "experience", "internship", "hackathon"}
PROVENANCE_LABELS = {
    "projects": "Projects",
    "experience": "Experience",
    "internship": "Internships",
    "hackathon": "Hackathons",
    "action_line": "resume",
}


@dataclass(frozen=True)
class ResumeLine:
    text: str
    section: str


@dataclass(frozen=True)
class Claim:
    text: str
    provenance: str
    source_section: str


_HEADING_RULES: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(pattern, re.IGNORECASE))
    for name, pattern in (
        ("projects", r"^(?:(?:selected|academic|personal|key|notable|major|technical)\s+)*projects?(?:\s*(?:&|and)\s*achievements?)?$"),
        ("internship", r"^internships?(?:\s+experience)?$"),
        ("experience", r"^(?:(?:work|professional|relevant|industry|employment)\s+)?experience$|^employment(?:\s+history)?$|^work\s+history$"),
        ("education", r"^education(?:\s*&\s*training)?$|^academic\s+background$|^academics?$"),
        ("skills", r"^(?:(?:technical|core|key|professional|software|development)\s+)?skills(?:\s*&\s*tools)?$|^technical\s+proficiencies$|^technologies(?:\s*&\s*tools)?$|^tools(?:\s*&\s*technologies)?$|^tech\s+stack$|^(?:core\s+)?competencies$"),
        ("summary", r"^(?:professional\s+)?summary$|^profile$|^professional\s+profile$|^about\s+me$|^(?:career\s+)?objective$|^career\s+summary$|^overview$"),
        ("certifications", r"^certifications?(?:\s*&\s*licenses?)?$|^licenses?\s*&\s*certifications?$"),
        ("awards", r"^awards?(?:\s*&\s*(?:honors?|achievements?))?$|^honors?$|^achievements?$"),
        ("publications", r"^publications?$|^research(?:\s*&\s*publications?)?$"),
        ("references", r"^references?$"),
        ("other", r"^languages?$|^interests?$|^volunteer(?:\s+experience)?$|^leadership(?:\s+experience)?$|^activities$"),
    )
)
_HACKATHON_RULE = re.compile(r"^hackathons?(?:\s*(?:&|and)\s*competitions?)?$", re.IGNORECASE)


def _heading_section(cleaned: str) -> str | None:
    text = cleaned.strip()
    text = re.sub(r"^[\*_`]+|[\*_`]+$", "", text).strip()
    if text.endswith(":"):
        text = text[:-1].strip()
    text = re.sub(r"\s+", " ", text)
    if len(text) > 60:
        return None
    if _HACKATHON_RULE.fullmatch(text):
        return "hackathon"
    for name, pattern in _HEADING_RULES:
        if pattern.fullmatch(text):
            return name
    return None


def iter_resume_lines(text: str) -> list[ResumeLine]:
    """Return non-empty content lines with their nearest detected section."""
    normalized = normalize_newlines(nfkc(text))
    section = "other"
    lines: list[ResumeLine] = []
    for raw in normalized.split("\n"):
        cleaned, _had_md, _had_bullet = clean_markup_line(raw)
        cleaned = cleaned.strip()
        if not cleaned:
            continue
        heading = _heading_section(cleaned)
        if heading is not None:
            section = heading
            continue
        inline = sanitize_inline(cleaned)
        if inline:
            lines.append(ResumeLine(text=inline, section=section))
    return lines


_ACTION_RE = re.compile(
    r"\b(?:built|developed|designed|implemented|created|led|automated|deployed|integrated|"
    r"analysed|analyzed|improved|reduced|launched|engineered|contributed|maintained|"
    r"prototyped|migrated|wrote|shipped|trained|optimized|optimised|streamlined|"
    r"delivered|architected|constructed|established|coordinated|drove|owned|spearheaded|"
    r"supported|applied|tested|evaluated|documented|diagnosed|resolved|mentored|"
    r"packaged|presented|analysed|analyzed|built|debugged|troubleshot|containerised|"
    r"containerized)\b",
    re.IGNORECASE,
)
_METRIC_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:%|percent\b|x\b|hours?\b|hrs?\b|days?\b|weeks?\b|months?\b|"
    r"users?\b|records?\b|customers?\b|requests?\b|rows?\b|minutes?\b|seconds?\b|ms\b)"
    r"|\b\d+(?:\.\d+)?\b",
    re.IGNORECASE,
)


def is_action_claim(text: str) -> bool:
    """True for a concrete action line: action verb plus tech term or metric."""
    return bool(_ACTION_RE.search(text)) and bool(extract_skill_hits(text) or _METRIC_RE.search(text))


def extract_claims(resume_text: str) -> list[Claim]:
    """Extract up to eight genuine, verbatim claims with truthful provenance."""
    lines = iter_resume_lines(resume_text)
    claims: list[Claim] = []
    seen: set[str] = set()
    for line in lines:
        in_claim_section = line.section in CLAIM_SECTIONS
        # A genuine claim is an action-bearing line (verb plus technology or
        # metric), not a bare job title, company line, or date range.
        if not is_action_claim(line.text):
            continue
        text = collapse_ws(line.text)
        if len(text) > MAX_CLAIM_LENGTH:
            text = truncate_at_words(text, MAX_CLAIM_LENGTH)
        if len(text) < MIN_CLAIM_LENGTH:
            continue
        fingerprint = text.casefold()
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        provenance = line.section if in_claim_section else "action_line"
        claims.append(Claim(text=text, provenance=provenance, source_section=line.section))
        if len(claims) >= MAX_CLAIMS:
            break
    return claims
