"""Build the literal five-line recruiter-ready shareable summary."""
from __future__ import annotations

from app.config import SUMMARY_LIST_LIMIT
from app.engine.match import MatchResult
from app.engine.text import sanitize_inline, truncate_at_words


def _bounded_items(prefix: str, items: list[str], limit: int = SUMMARY_LIST_LIMIT, sep: str = ", ") -> str:
    full = prefix + sep.join(items) + "."
    if len(full) <= limit:
        return full
    for take in range(len(items) - 1, 0, -1):
        remaining = len(items) - take
        candidate = prefix + sep.join(items[:take]) + f" … (+{remaining} more)."
        if len(candidate) <= limit:
            return candidate
    return prefix + f"({len(items)} items — see dashboard for the full lists)."


def _short_claim(anchor: str, limit: int = 48) -> str:
    clean = sanitize_inline(anchor)
    return truncate_at_words(clean, limit)


def build_summary(result: MatchResult, questions: list[dict]) -> dict:
    """Return five and only five meaningful physical lines."""
    ledger = result.ledger
    score_display = f"{result.score_tenths / 10:.1f}"
    lines: list[str] = []
    lines.append(
        sanitize_inline(
            f"Shortlist Lens — Match score: {score_display}/100 ({result.band['label']}); "
            f"{ledger['matched_count']} matched, {ledger['gap_count']} gaps across {ledger['total_skills']} JD skills."
        )
    )

    matched_items = [f"{item['skill']} ({item['requirement']})" for item in result.matched]
    lines.append(
        _bounded_items("Matched skills: ", matched_items) if matched_items else "Matched skills: None."
    )

    gap_items = [f"{item['skill']} ({item['requirement']})" for item in result.gaps]
    lines.append(
        _bounded_items("Gap skills: ", gap_items) if gap_items else "Gap skills: None identified."
    )

    focus_items: list[str] = []
    for question in questions:
        if question["kind"] == "missing_required":
            focus_items.append(f"{question['anchor']} (required gap)")
        elif question["kind"] == "missing_preferred":
            focus_items.append(f"{question['anchor']} (preferred gap)")
        else:
            focus_items.append(f"“{_short_claim(question['anchor'])}” (resume claim)")
    lines.append(_bounded_items("Screening focus: ", focus_items, sep="; "))

    req = ledger["required"]
    pref = ledger["preferred"]
    parts: list[str] = []
    if req["total"]:
        parts.append(f"{req['matched']} of {req['total']} required skills evidenced")
    else:
        parts.append("no required skills recognised")
    if pref["total"]:
        parts.append(f"{pref['matched']} of {pref['total']} preferred skills evidenced")
    else:
        parts.append("no preferred skills recognised")
    lines.append(
        sanitize_inline(
            "Evidence note: " + "; ".join(parts) + ". Confirm gaps and quoted claims in interview."
        )
    )

    assert len(lines) == 5
    assert all(isinstance(line, str) and line and "\n" not in line and "\r" not in line for line in lines)
    return {"lines": lines, "text": "\n".join(lines)}
