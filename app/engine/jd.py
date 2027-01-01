"""Classify skills in a pasted job description as required or preferred."""
from __future__ import annotations

from dataclasses import dataclass
import re

from app.config import MAX_JD_CHARS
from app.engine.taxonomy import SkillSpec, extract_skill_hits
from app.engine.text import clean_markup_line
from app.errors import AppError


@dataclass(frozen=True)
class JDRequirement:
    canonical: str
    category: str
    requirement: str  # "required" | "preferred"
    order: int
    probe: str


# Longest/most specific label forms are tried first.
_REQUIRED_LABELS = (
    r"required\s+(?:skills?|qualifications?|experience|competencies)",
    r"must[\s-]+have(?:\s+(?:skills?|qualifications?))?",
    r"minimum\s+qualifications?",
    r"basic\s+qualifications?",
    r"required",
    r"requirements?",
)
_PREFERRED_LABELS = (
    r"preferred\s+(?:skills?|qualifications?|experience)",
    r"nice[\s-]+to[\s-]+have(?:\s+skills?)?",
    r"good[\s-]+to[\s-]+have(?:\s+skills?)?",
    r"desired\s+(?:skills?|qualifications?)",
    r"bonus(?:\s+skills?)?",
    r"preferred",
    r"desired",
    r"a\s+plus",
)


def _label_regex(cue: str) -> re.Pattern[str]:
    return re.compile(r"^(" + cue + r")(?=\s*[:\-–—]|\s*$|\s+)", re.IGNORECASE)


_LABEL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    sorted(
        [
            ("required", _label_regex(cue))
            for cue in _REQUIRED_LABELS
        ]
        + [("preferred", _label_regex(cue)) for cue in _PREFERRED_LABELS],
        key=lambda item: len(item[1].pattern),
        reverse=True,
    )
)

_REQ_INLINE_RE = re.compile(
    r"\b(?:required|must(?:[\s-]+have)?|minimum|needs?|needed)\b", re.IGNORECASE
)
_PREF_INLINE_RE = re.compile(
    r"\b(?:preferred|prefers?|prefer|nice[\s-]+to[\s-]+have|good[\s-]+to[\s-]+have|bonus|a plus|plus if|desired)\b",
    re.IGNORECASE,
)

# A coordination boundary: comma (optionally followed by a conjunction), or a
# standalone conjunction. Splitting happens only when BOTH sides carry a cue.
_CORE_BOUNDARY_RE = re.compile(
    r"\s*,\s*(?:(?:and|but|while|whereas|or|yet)\b)?|\s+(?:and|but|while|whereas|or|yet)\b",
    re.IGNORECASE,
)
_SEMICOLON_BOUNDARY_RE = re.compile(r"(?<=;)\s*")
_SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?])\s+")


def _strip_label_separator(remainder: str) -> str:
    return remainder.lstrip(" \t:-–—").strip()


def _match_leading_label(cleaned: str, had_bullet: bool = False) -> tuple[str, str] | None:
    for kind, pattern in _LABEL_PATTERNS:
        match = pattern.match(cleaned)
        if match:
            # "Requirements analysis", "Requirements gathering", etc. are
            # common soft-skill phrases, especially as bullets under Preferred.
            # The bare word "Requirements" is only a label when it is a real
            # heading (colon/dash/EOL/qualifier) or directly introduces skill
            # names ("Requirements Python and SQL") on an unbulleted line.
            if match.group(1).lower().startswith("requirement"):
                if had_bullet:
                    continue
                after = cleaned[match.end():]
                stripped_after = after.lstrip(" \t")
                direct_delimiter = after[:1] in {":", "-", "–", "—"} or not after.strip()
                qualifier = bool(re.match(r"(?:&|\(|and\b|/|,)", stripped_after, re.IGNORECASE))
                if not direct_delimiter and not qualifier:
                    hits = extract_skill_hits(stripped_after)
                    if not hits or hits[0].start != 0:
                        continue
            return kind, _strip_label_separator(cleaned[match.end():])
    return None


_NEUTRAL_HEADING_RE = re.compile(
    r"^(?:"
    r"about\s+(?:us|you|the\s+(?:role|team|company|opportunity|job|position)|this\s+(?:role|job|position)|the\s+team)"
    r"|role\s+(?:overview|summary|description)|job\s+(?:overview|summary|description)|position\s+overview|overview|summary"
    r"|(?:day[\s-]+to[\s-]+day\s+)?(?:key\s+|main\s+|your\s+|job\s+|primary\s+)?(?:responsibilities|duties)(?:\s+(?:and|&)\s+(?:duties|responsibilities))?"
    r"|what\s+you(?:['’]ll|\s+will|\s+would)?\s+(?:(?:actually|really|typically)\s+)?(?:be\s+)?(?:doing|do|working\s+on|work\s+on|own|be\s+responsible\s+for|responsible\s+for)"
    r"|what\s+you(?:['’]ll|\s+will|\s+would)?\s+(?:(?:really|actually)\s+)?(?:bring|need|have|require|offer)(?:\s+(?:to|for)\s+(?:the\s+)?(?:role|team|table|job|position|us))?"
    r"|what\s+you(?:['’]ll|\s+will)?\s+need(?:\s+to\s+succeed)?"
    r"|what\s+(?:we(?:['’]re|\s+are)?\s+(?:(?:really|actually)\s+)?looking\s+for|we\s+(?:really\s+)?look\s+for|we\s+(?:really\s+)?need(?:\s+from\s+you)?|you\s+(?:bring|need|have))"
    r"|who\s+you\s+are|who\s+we\s+are|who\s+we(?:['’]re|\s+are)\s+looking\s+for"
    r"|who\s+you(?:['’]ll|\s+will)?\s+(?:be\s+)?(?:working|work)\s+with"
    r"|your\s+(?:qualifications?|skills?(?:\s+(?:and|&)\s+(?:experience|tools?|technologies))?|experience(?:\s+(?:and|&)\s+skills?)?|profile|background|role|responsibilities|impact|mission|strengths|expertise|toolkit)"
    r"|(?:the\s+)?ideal\s+candidate(?:\s+(?:has|will\s+have|should\s+have|would\s+have|is|profile))?"
    r"|you\s+(?:have|bring|need|possess|will\s+have)|you(?:['’]ll|\s+will)\s+(?:have|bring|need|be)"
    r"|you(?:\s+might|\s+may|\s+would|\s+could|['’]d)?\s+be\s+a\s+(?:good|great|strong|perfect)\s+fit(?:\s+if)?"
    r"|we(?:['’]re|\s+are)\s+(?:(?:really|actually)\s+)?looking\s+for"
    r"|(?:minimum\s+|basic\s+|preferred\s+|required\s+)?qualifications?(?:\s+(?:and|&)\s+(?:skills?|requirements?))?"
    r"|(?:technical\s+|core\s+|key\s+|professional\s+)?skills(?:\s+(?:and|&)\s+(?:tools?|technologies|experience))?"
    r"|(?:professional\s+|work\s+|relevant\s+|industry\s+)?experience|employment\s+history|education(?:al\s+background)?"
    r"|(?:job|base|hiring|work|office|primary|preferred|reporting)\s+location(?:\s*:.*)?"
    r"|(?:office\s+|work\s+)?location(?:\s*:.*)?"
    r"|the\s+(?:role|opportunity|team|mission)"
    r"|why\s+(?:join\s+us|work\s+here|this\s+role|you(?:['’]ll|\s+will)\s+love\s+it)"
    r"|benefits(?:\s+and\s+perks)?|perks(?:\s+and\s+benefits)?|what\s+we\s+offer|we\s+offer|how\s+we\s+work"
    r"|who\s+we\s+are|our\s+(?:team|story|mission|culture|values)"
    r"|how\s+to\s+apply|next\s+steps|(?:hiring|interview)\s+process|equal\s+opportunity(?:\s+employer)?|eeo"
    r")$",
    re.IGNORECASE,
)


def _looks_like_other_heading(cleaned: str, had_markdown_heading: bool, had_bullet: bool) -> bool:
    # A bulleted line is content, never a section heading. This prevents a soft
    # requirement such as "- Excellent communication skills" from resetting a
    # Required/Preferred section and silently dropping later skills.
    if had_bullet:
        return False
    if had_markdown_heading:
        return True
    words = cleaned.split()
    if cleaned.endswith(":") and len(words) <= 10:
        return True
    normalized = cleaned.strip().rstrip(":–—- ").strip()
    if _NEUTRAL_HEADING_RE.fullmatch(normalized):
        return True
    # A short, unpunctuated wh-question/title without any skill or inline cue
    # is a section lead-in (e.g. "What makes a great fit here"), not a skill
    # bullet. Bulleted lines returned above, so soft-skill bullets stay content.
    if (
        len(words) <= 9
        and not re.search(r"[.!?]$", normalized)
        and re.match(r"^(?:what|who|why|how|where|when)\b", normalized, re.IGNORECASE)
        and not (_has_required_cue(normalized) or _has_preferred_cue(normalized))
        and not extract_skill_hits(normalized)
    ):
        return True
    return False


def _has_required_cue(text: str) -> bool:
    return bool(_REQ_INLINE_RE.search(text))


def _has_preferred_cue(text: str) -> bool:
    return bool(_PREF_INLINE_RE.search(text))


def _split_by_both_cued_boundary(segment: str) -> list[str]:
    """Recursively split where both coordinated sides carry their own cue.

    An uncued left side stays joined to a cued right side, so a trailing cue
    scopes over a whole list ("Python, SQL, and Docker are required").
    """
    for match in _CORE_BOUNDARY_RE.finditer(segment):
        left = segment[:match.start()]
        right = segment[match.end():]
        if not left.strip() or not right.strip():
            continue
        if (_has_required_cue(left) or _has_preferred_cue(left)) and (
            _has_required_cue(right) or _has_preferred_cue(right)
        ):
            return _split_by_both_cued_boundary(left) + _split_by_both_cued_boundary(right)
    return [segment]


def _label_core_clause(clause: str) -> list[tuple[str, str]]:
    """Return (text, label) spans for an unlabelled (Core-state) clause."""
    spans: list[tuple[str, str]] = []
    for statement in _SEMICOLON_BOUNDARY_RE.split(clause):
        for sentence in _SENTENCE_BOUNDARY_RE.split(statement):
            for segment in _split_by_both_cued_boundary(sentence):
                has_req = _has_required_cue(segment)
                has_pref = _has_preferred_cue(segment)
                if has_pref and not has_req:
                    label = "preferred"
                elif has_req:
                    # Includes the deliberate Required > Preferred fallback for a
                    # genuinely inseparable span carrying both cues.
                    label = "required"
                else:
                    label = "core"
                spans.append((segment, label))
    return spans


def parse_jd(jd_text: str) -> list[JDRequirement]:
    """Parse a JD into a de-duplicated, labelled requirement list."""
    trimmed = jd_text.strip()
    if not trimmed:
        raise AppError("empty_jd", "Paste a job description so we have something to compare against.", field="jd")
    if len(trimmed) > MAX_JD_CHARS:
        raise AppError(
            "jd_too_long",
            f"This job description is longer than {MAX_JD_CHARS:,} characters. Shorten it and try again.",
            status_code=413,
            field="jd",
        )

    state = "core"
    raw_order: dict[str, int] = {}
    raw_labels: dict[str, set[str]] = {}
    raw_specs: dict[str, SkillSpec] = {}
    next_order = 0

    def record(spec: SkillSpec, label: str) -> None:
        nonlocal next_order
        if spec.canonical not in raw_order:
            raw_order[spec.canonical] = next_order
            next_order += 1
            raw_specs[spec.canonical] = spec
        raw_labels.setdefault(spec.canonical, set()).add(label)

    for raw_line in trimmed.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        cleaned, had_md, had_bullet = clean_markup_line(raw_line)
        if not cleaned:
            continue

        leading = _match_leading_label(cleaned, had_bullet)
        if leading is not None:
            state, remainder = leading
            if not remainder:
                continue
            for hit in extract_skill_hits(remainder):
                record(hit.spec, state)
            continue

        if _looks_like_other_heading(cleaned, had_md, had_bullet):
            state = "core"
            continue

        if state in {"required", "preferred"}:
            for hit in extract_skill_hits(cleaned):
                record(hit.spec, state)
        else:
            for segment, label in _label_core_clause(cleaned):
                for hit in extract_skill_hits(segment):
                    record(hit.spec, label)

    raw_required = {name for name, labels in raw_labels.items() if "required" in labels}
    raw_preferred = {name for name, labels in raw_labels.items() if "preferred" in labels}
    raw_core = {name for name, labels in raw_labels.items() if "core" in labels}

    # Authoritative truth table:
    # explicit Required exists -> Required plus Preferred, Core ignored;
    # no explicit Required -> Core promoted to Required, Preferred stays preferred.
    if raw_required:
        chosen: dict[str, str] = {}
        for name in raw_order:
            if name in raw_required:
                chosen[name] = "required"
            elif name in raw_preferred:
                chosen[name] = "preferred"
    else:
        chosen = {}
        for name in raw_order:
            if name in raw_core:
                chosen[name] = "required"
            elif name in raw_preferred:
                chosen[name] = "preferred"

    if not chosen:
        raise AppError(
            "no_skills_in_jd",
            "We couldn't recognise any skills in this job description. Add specific skills such as Python, SQL, or REST APIs and try again.",
            status_code=422,
            field="jd",
        )

    requirements: list[JDRequirement] = []
    for name in sorted(chosen, key=lambda item: raw_order[item]):
        spec = raw_specs[name]
        requirements.append(
            JDRequirement(
                canonical=spec.canonical,
                category=spec.category,
                requirement=chosen[name],
                order=raw_order[name],
                probe=spec.probe,
            )
        )
    return requirements
