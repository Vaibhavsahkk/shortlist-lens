"""Exactly three screening questions grounded in gaps or verbatim claims."""
from __future__ import annotations

from app.engine.claims import PROVENANCE_LABELS, Claim
from app.engine.text import truncate_at_words
from app.errors import AppError


def _gap_templates(gap: dict, other: str | None) -> list[str]:
    skill = gap["skill"]
    label = gap["requirement"]
    probe = gap["probe"]
    templates = [
        f"Your resume doesn't yet show {skill}, which this JD lists as {label}. "
        f"Describe how you would {probe} — what would you do first, and how would you know it worked?",
    ]
    if other:
        templates.append(
            f"You show {other} on your resume, but {skill} ({label} here) isn't evident yet. "
            f"How would you combine them to {probe}, and what would you check before relying on it in production?"
        )
    else:
        templates.append(
            f"This role lists {skill} as {label}, but your resume doesn't show it yet. "
            f"What small project would you build to practise {skill}, and how would you test it?"
        )
    templates.extend(
        [
            f"If a teammate handed you a task that required {skill}, what would you do in your first hour, "
            f"and what would you ask to make sure you {probe}?",
            f"How would you explain {skill} to a non-technical stakeholder, and what concrete example "
            f"would you use to show how you would {probe}?",
        ]
    )
    return templates


def _claim_templates(claim: Claim) -> list[str]:
    excerpt = truncate_at_words(claim.text, 140)
    return [
        f"Your resume mentions “{excerpt}”. Walk me through what you personally contributed, "
        f"the hardest technical decision you made, and how you verified it worked.",
        f"You described “{excerpt}”. Tell me about a failure or surprise during that work: "
        f"how did you diagnose it, and what changed as a result?",
        f"Your resume includes “{excerpt}”. If you had to extend that work for a client with more data "
        f"or a new integration, what would you change first and why?",
    ]


def generate_questions(
    gaps: list[dict],
    claims: list[Claim],
    matched: list[dict],
    requirement_probes: dict[str, str],
) -> list[dict]:
    """Return exactly three unique questions targeting only eligible atoms.

    Eligible targets are missing skills from this run and genuine extracted
    resume claims. Already-matched skills can only be supporting context in a
    gap question, never the question's target.
    """
    other = None
    if matched:
        required_match = next((item for item in matched if item["requirement"] == "required"), None)
        other = (required_match or matched[0])["skill"]

    atoms: list[dict] = []
    for wanted in ("required", "preferred"):
        for gap in gaps:
            if gap["requirement"] != wanted:
                continue
            gap_with_probe = dict(gap)
            gap_with_probe["probe"] = requirement_probes[gap["skill"]]
            atoms.append(
                {
                    "kind": "missing_required" if wanted == "required" else "missing_preferred",
                    "anchor": gap["skill"],
                    "variants": _gap_templates(gap_with_probe, other),
                    "rationale": (
                        f"{'Required' if wanted == 'required' else 'Preferred'} gap — "
                        f"{gap['skill']} is listed as {wanted} in this JD and not evidenced on this resume."
                    ),
                    "provenance": None,
                }
            )
    for claim in claims:
        label = PROVENANCE_LABELS.get(claim.provenance, "resume")
        if claim.provenance == "action_line":
            rationale = "Resume claim — verbatim achievement line from the resume; verify ownership and depth."
        else:
            rationale = f"Resume claim — verbatim from the {label} section; verify ownership and depth."
        atoms.append(
            {
                "kind": "resume_claim",
                "anchor": truncate_at_words(claim.text, 140),
                "variants": _claim_templates(claim),
                "rationale": rationale,
                "provenance": claim.provenance,
            }
        )

    if not atoms:
        raise AppError(
            "insufficient_evidence_for_questions",
            "Every recognised skill in this job description is matched on the resume, but no project "
            "or experience claim was found to ground screening questions. No questions were generated — "
            "review the resume manually or ask for a version with project detail.",
            status_code=422,
            field=None,
        )

    selected: list[dict] = []
    used_text: set[str] = set()
    # At most four gap variants and three claim variants exist per atom.
    for round_index in range(6):
        for atom_index, atom in enumerate(atoms):
            variants = atom["variants"]
            if not variants:
                continue
            start = (round_index + atom_index) % len(variants)
            for offset in range(len(variants)):
                text = variants[(start + offset) % len(variants)]
                if text in used_text:
                    continue
                used_text.add(text)
                selected.append(
                    {
                        "position": len(selected) + 1,
                        "kind": atom["kind"],
                        "anchor": atom["anchor"],
                        "text": text,
                        "rationale": atom["rationale"],
                        "provenance": atom["provenance"],
                    }
                )
                break
            if len(selected) == 3:
                return selected

    # Defensive invariant: every atom has >=3 distinct variants, so this is
    # unreachable for valid inputs. Never return a silently short list.
    raise RuntimeError("question_generation_invariant_failed")
