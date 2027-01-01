"""Pure text and boundary helpers for the Shortlist Lens engine.

No I/O, clocks, randomness or framework types live here. Everything is a
deterministic function of its string inputs.
"""
from __future__ import annotations

import re
import unicodedata

# Markdown ATX heading marker at the start of a line (e.g. "## Required Skills").
_MD_HEADING_RE = re.compile(r"^[ \t]{0,3}#{1,6}[ \t]+")
# Bullet glyphs or numbering at the start of a line. Only stripped when followed
# by whitespace, so "C++" or "-5 degrees" are never mistaken for bullets.
_BULLET_RE = re.compile(
    r"^[ \t]*(?:[-*+\u2022\u25cf\u25aa\u25e6\u2023\u00b7\u2013\u2014\u2713\u2714\u25a0]+|"
    r"\d{1,2}[.)]|\(\d{1,2}\))[ \t]+"
)
_WS_RE = re.compile(r"\s+")
_SPACES_RE = re.compile(r" +")


def normalize_newlines(text: str) -> str:
    """Normalise CRLF/CR to LF so line indexes are stable across platforms."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def split_lines(text: str) -> list[str]:
    """Split on real line breaks only (not on exotic Unicode separators)."""
    return normalize_newlines(text).split("\n")


def nfkc(text: str) -> str:
    """Compatibility-normalise for matching while keeping line breaks."""
    return unicodedata.normalize("NFKC", text)


def collapse_ws(text: str) -> str:
    """Collapse every run of Unicode whitespace to one space and trim."""
    return _WS_RE.sub(" ", text).strip()


def sanitize_inline(text: str) -> str:
    """Return a single safe display line.

    * every Unicode whitespace / line separator (space, tab, CR, LF, FF, VT,
      NEL U+0085, LS U+2028, PS U+2029, ...) collapses to one ASCII space;
    * C0 and C1 control characters that are not whitespace are removed;
    * the result is trimmed and contains no newline of any kind.
    """
    out: list[str] = []
    for ch in text:
        if ch.isspace():
            out.append(" ")
        elif unicodedata.category(ch) == "Cc":
            # C0 (U+0000-U+001F) / C1 (U+0080-U+009F) non-whitespace controls.
            continue
        else:
            out.append(ch)
    return _SPACES_RE.sub(" ", "".join(out)).strip()


def strip_bullet(text: str) -> tuple[str, bool]:
    """Strip one leading bullet/numbering glyph; return (text, had_bullet)."""
    match = _BULLET_RE.match(text)
    if not match:
        return text, False
    return text[match.end():], True


def clean_markup_line(raw: str) -> tuple[str, bool, bool]:
    """Strip markdown heading markers and bullet glyphs.

    Returns ``(cleaned, had_markdown_heading, had_bullet)``. Surrounding
    whitespace is removed. Wording is otherwise untouched.
    """
    had_md = bool(_MD_HEADING_RE.match(raw))
    line = _MD_HEADING_RE.sub("", raw, count=1) if had_md else raw
    line = line.strip()
    line, had_bullet = strip_bullet(line)
    return line.strip(), had_md, had_bullet


def truncate_at_words(text: str, limit: int, ellipsis: str = "\u2026") -> str:
    """Shorten ``text`` to at most ``limit`` characters at a word boundary.

    If shortening happens the result visibly ends with ``ellipsis`` and the
    limit includes the ellipsis. A single unbroken token longer than the
    budget is the only case that falls back to a hard cut.
    """
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    if limit <= len(ellipsis):
        return ellipsis[:limit]
    budget = limit - len(ellipsis)
    candidate = text[:budget]
    if len(candidate) < len(text) and not text[budget].isspace():
        # The cut would land inside a word: retreat to the previous space.
        idx = candidate.rfind(" ")
        cut = candidate[:idx] if idx > 0 else candidate
    else:
        cut = candidate
    cut = cut.rstrip()
    # Tidy dangling separators left at the cut point.
    cut = cut.rstrip(",;:\u2013\u2014-").rstrip()
    if not cut:
        # Unbroken token with no word boundary: deterministic hard fallback.
        cut = candidate.rstrip()
    if cut.endswith(ellipsis):
        return cut[:limit]
    return cut + ellipsis


def window_snippet(line: str, start: int, end: int, limit: int = 160) -> str:
    """Return a <= ``limit`` char window of ``line`` around ``line[start:end]``.

    The line is assumed to be whitespace-normalised already. The window keeps
    the whole matched span, prefers roughly balanced context on both sides,
    clips only at word boundaries and marks every clipped side with a visible
    ellipsis (U+2026). Lines already within the limit are returned verbatim.
    """
    line = line.strip()
    length = len(line)
    if length <= limit:
        return line
    start = max(0, min(start, length))
    end = max(start, min(end, length))
    left = "\u2026"
    right = "\u2026"
    avail = limit - len(right) - len(left)
    span = end - start
    if span > avail:
        # Degenerate guard: alias itself is longer than the whole budget.
        return line[start:start + limit - len(right)] + right
    desired = start - max(0, (avail - span) // 2)
    s = max(0, desired)
    if s > 0:
        # Advance to the next word start if we landed inside a word.
        while s < start and not line[s - 1].isspace():
            s += 1
        while s < start and line[s].isspace():
            s += 1
    left_marker = left if s > 0 else ""
    budget_end = s + (limit - len(left_marker) - len(right))
    if budget_end >= length:
        e = length
        right_marker = ""
    else:
        e = budget_end
        if not line[e].isspace():
            # Retreat to the previous whitespace but never into the alias.
            idx = line.rfind(" ", end, e)
            if idx > 0:
                e = idx
            elif line[e - 1].isspace():
                pass
            else:
                e = end
        right_marker = right
    middle = line[s:e].strip()
    snippet = left_marker + middle + right_marker
    return snippet[:limit]
