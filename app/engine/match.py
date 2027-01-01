"""Evidence-based scoring with an integer, half-up one-decimal formula."""
from __future__ import annotations

from dataclasses import dataclass

from app.config import MAX_EVIDENCE_SNIPPET
from app.engine.claims import CLAIM_SECTIONS, is_action_claim, iter_resume_lines
from app.engine.jd import JDRequirement
from app.engine.taxonomy import extract_skill_hits
from app.engine.text import collapse_ws, window_snippet

HALF_UNITS = {"required": 2, "preferred": 1}


@dataclass(frozen=True)
class ResumeEvidence:
    canonical: str
    kind: str  # "experience" | "mention"
    snippet: str
    section: str


@dataclass(frozen=True)
class MatchResult:
    score: float
    score_tenths: int
    band: dict[str, str]
    ledger: dict
    matched: list[dict]
    gaps: list[dict]


def band_for_tenths(tenths: int) -> dict[str, str]:
    """Bands operate on the rounded display score (tenths of a percent)."""
    if tenths >= 800:
        return {"key": "strong", "label": "Strong fit"}
    if tenths >= 600:
        return {"key": "moderate", "label": "Moderate fit"}
    if tenths >= 400:
        return {"key": "partial", "label": "Partial fit"}
    return {"key": "low", "label": "Low fit"}


def extract_resume_evidence(resume_text: str) -> dict[str, ResumeEvidence]:
    """Find each evidenced skill and select its best supporting resume line."""
    chosen: dict[str, ResumeEvidence] = {}
    for line in iter_resume_lines(resume_text):
        hits = extract_skill_hits(line.text)
        if not hits:
            continue
        experience_backed = line.section in CLAIM_SECTIONS or is_action_claim(line.text)
        kind = "experience" if experience_backed else "mention"
        collapsed = collapse_ws(line.text)
        for hit in hits:
            canonical = hit.spec.canonical
            previous = chosen.get(canonical)
            if previous is not None and (previous.kind == "experience" or kind == "mention"):
                continue
            needle = collapse_ws(hit.text)
            position = collapsed.lower().find(needle.lower())
            if position < 0:
                position = 0
            snippet = window_snippet(
                collapsed,
                position,
                position + len(needle),
                limit=MAX_EVIDENCE_SNIPPET,
            )
            chosen[canonical] = ResumeEvidence(canonical, kind, snippet, line.section)
    return chosen


def match_requirements(
    requirements: list[JDRequirement],
    evidence: dict[str, ResumeEvidence],
) -> MatchResult:
    """Partition JD skills into matched and gaps, then compute the score."""
    total_half = sum(HALF_UNITS[req.requirement] for req in requirements)
    earned_half = 0
    matched: list[dict] = []
    gaps: list[dict] = []
    required_total = required_matched = preferred_total = preferred_matched = 0

    for req in requirements:
        half = HALF_UNITS[req.requirement]
        weight = half / 2
        if req.requirement == "required":
            required_total += 1
        else:
            preferred_total += 1
        hit = evidence.get(req.canonical)
        if hit is not None:
            earned_half += half
            if req.requirement == "required":
                required_matched += 1
            else:
                preferred_matched += 1
            matched.append(
                {
                    "skill": req.canonical,
                    "category": req.category,
                    "requirement": req.requirement,
                    "weight": weight,
                    "evidence": {"snippet": hit.snippet, "kind": hit.kind},
                }
            )
        else:
            gaps.append(
                {
                    "skill": req.canonical,
                    "category": req.category,
                    "requirement": req.requirement,
                    "weight": weight,
                    "probing_priority": "high" if req.requirement == "required" else "medium",
                }
            )

    # Half-units: required=2, preferred=1. Percent tenths with round-half-up:
    # 1000 * E / T rounded half-up == floor((2000 * E + T) / (2 * T)).
    tenths = (2000 * earned_half + total_half) // (2 * total_half)
    score = tenths / 10
    ledger = {
        "earned_weight": earned_half / 2,
        "total_weight": total_half / 2,
        "matched_count": len(matched),
        "gap_count": len(gaps),
        "total_skills": len(requirements),
        "required": {"matched": required_matched, "total": required_total},
        "preferred": {"matched": preferred_matched, "total": preferred_total},
        "weights": {"required": 1.0, "preferred": 0.5},
        "rounding": "half_up_1dp",
    }
    return MatchResult(
        score=score,
        score_tenths=tenths,
        band=band_for_tenths(tenths),
        ledger=ledger,
        matched=matched,
        gaps=gaps,
    )
