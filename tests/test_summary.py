from __future__ import annotations

from app.engine.match import MatchResult
from app.engine.pipeline import analyze
from app.engine.summary import build_summary
from app.ingest import extract_resume


def test_fixture_summary_is_literal_five_lines(data_dir) -> None:
    text, _ = extract_resume((data_dir / "resumes" / "aisha_khan_ai_builder.txt").read_bytes(), "a.txt")
    jd = (data_dir / "jds" / "jd_ai_solutions_engineer.md").read_text(encoding="utf-8")
    out = analyze(text, jd, "txt")
    summary = out["summary"]
    assert len(summary["lines"]) == 5
    assert summary["text"] == "\n".join(summary["lines"])
    assert len(summary["text"].split("\n")) == 5
    assert "\r" not in summary["text"]
    assert not summary["text"].endswith("\n")
    assert all(line.strip() for line in summary["lines"])
    assert summary["lines"][0].startswith("Shortlist Lens — Match score: 93.8/100 (Strong fit)")
    assert "9 matched, 1 gaps across 10 JD skills." in summary["lines"][0]
    assert summary["lines"][1].startswith("Matched skills: Python (required)")
    assert summary["lines"][2] == "Gap skills: Docker (preferred)."
    assert "Docker (preferred gap)" in summary["lines"][3]
    assert "(resume claim)" in summary["lines"][3]
    assert "6 of 6 required skills evidenced" in summary["lines"][4]
    assert "3 of 4 preferred skills evidenced" in summary["lines"][4]


def test_fixture_rohan_summary_gap_focus(data_dir) -> None:
    text, fmt = extract_resume((data_dir / "resumes" / "rohan_verma_fde.pdf").read_bytes(), "r.pdf")
    jd = (data_dir / "jds" / "jd_ai_solutions_engineer.md").read_text(encoding="utf-8")
    lines = analyze(text, jd, fmt)["summary"]["lines"]
    assert len(lines) == 5
    assert "75.0/100 (Moderate fit); 7 matched, 3 gaps across 10 JD skills." in lines[0]
    assert "Prompt Engineering (required gap)" in lines[3]
    assert "RAG (preferred gap)" in lines[3]
    assert "AI Agents (preferred gap)" in lines[3]
    assert "resume claim" not in lines[3]


def test_all_matched_summary_has_none_identified_for_gaps() -> None:
    resume = "Projects\nBuilt a Python tool that reduced manual checks by 40%."
    lines = analyze(resume, "Required: Python", "txt")["summary"]["lines"]
    assert len(lines) == 5
    assert lines[2] == "Gap skills: None identified."
    assert "No gaps" not in lines[2]
    assert "resume claim" in lines[3]


def test_zero_matched_summary_says_none_and_zero_score() -> None:
    lines = analyze("I like gardening and reading history.", "Required: Python, SQL", "txt")["summary"]["lines"]
    assert len(lines) == 5
    assert "0.0/100 (Low fit); 0 matched, 2 gaps across 2 JD skills." in lines[0]
    assert lines[1] == "Matched skills: None."
    assert lines[2] == "Gap skills: Python (required), SQL (required)."
    assert "0 of 2 required skills evidenced" in lines[4]


def test_preferred_only_summary_avoids_zero_over_zero() -> None:
    lines = analyze("Built with Docker for reporting.", "Preferred: Docker, Kubernetes", "txt")["summary"]["lines"]
    assert len(lines) == 5
    assert "0/0" not in lines[4]
    assert "no required skills recognised" in lines[4]
    assert "1 of 2 preferred skills evidenced" in lines[4]


def test_no_preferred_summary_avoids_zero_over_zero() -> None:
    lines = analyze("I like gardening.", "Required: Python, SQL", "txt")["summary"]["lines"]
    assert "0/0" not in lines[4]
    assert "no preferred skills recognised" in lines[4]


def test_summary_updates_between_runs(data_dir) -> None:
    jd = (data_dir / "jds" / "jd_ai_solutions_engineer.md").read_text(encoding="utf-8")
    a, _ = extract_resume((data_dir / "resumes" / "aisha_khan_ai_builder.txt").read_bytes(), "a.txt")
    s, _ = extract_resume((data_dir / "resumes" / "sofia_alvarez_backend.txt").read_bytes(), "s.txt")
    one = analyze(a, jd, "txt")["summary"]["text"]
    two = analyze(s, jd, "txt")["summary"]["text"]
    assert one != two
    assert "93.8/100" in one and "50.0/100" in two


def _dummy_result(n_matched: int, n_gaps: int) -> MatchResult:
    matched = [
        {"skill": f"Skill{i:02d}", "requirement": "required" if i < 4 else "preferred"}
        for i in range(n_matched)
    ]
    gaps = [
        {"skill": f"GapSkill{i:02d}", "requirement": "required" if i < 2 else "preferred"}
        for i in range(n_gaps)
    ]
    total = n_matched + n_gaps
    req_m = sum(1 for m in matched if m["requirement"] == "required")
    req_t = sum(1 for m in matched + gaps if m["requirement"] == "required")
    pref_m = n_matched - req_m
    pref_t = total - req_t
    return MatchResult(
        score=66.7,
        score_tenths=667,
        band={"key": "moderate", "label": "Moderate fit"},
        ledger={
            "matched_count": n_matched,
            "gap_count": n_gaps,
            "total_skills": total,
            "required": {"matched": req_m, "total": req_t},
            "preferred": {"matched": pref_m, "total": pref_t},
        },
        matched=matched,
        gaps=gaps,
    )


def test_long_skill_lists_truncate_at_complete_item_boundaries() -> None:
    result = _dummy_result(24, 4)
    questions = [
        {"kind": "missing_required", "anchor": "GapSkill00"},
        {"kind": "missing_preferred", "anchor": "GapSkill02"},
        {"kind": "missing_required", "anchor": "GapSkill01"},
    ]
    summary = build_summary(result, questions)
    assert len(summary["lines"]) == 5
    line2 = summary["lines"][1]
    assert len(line2) <= 240
    assert "(+2 more)." in line2 or "(+" in line2
    # Only complete "SkillNN (required|preferred)" items separated by commas.
    body = line2[len("Matched skills: "):]
    assert all(part.strip().startswith("Skill") for part in body.split(" …")[0].split(","))


def test_line4_long_focus_truncates_safely() -> None:
    result = _dummy_result(1, 1)
    questions = [
        {"kind": "resume_claim", "anchor": "Built a Python reporting service that reduced manual review time by 40% across twelve teams."},
        {"kind": "resume_claim", "anchor": "Created reusable evaluation checklists for LLM responses and presented findings to sixty peers."},
        {"kind": "missing_required", "anchor": "GapSkill00"},
    ]
    summary = build_summary(result, questions)
    assert len(summary["lines"]) == 5
    assert len(summary["lines"][3]) <= 240
    assert summary["lines"][3].startswith("Screening focus: ")
    assert "(+1 more)." in summary["lines"][3]
    assert "…" in summary["lines"][3]


def test_unicode_separators_and_controls_cannot_break_five_lines() -> None:
    result = _dummy_result(1, 1)
    questions = [
        {"kind": "resume_claim", "anchor": "Built a tool\u2028with a hidden line separator and\u2029paragraph break.\r\nSecond line\nthird line\twith tab."},
        {"kind": "resume_claim", "anchor": "Developed a service\x0bwith vertical tab\x0cand form feed\x00and NUL."},
        {"kind": "missing_required", "anchor": "GapSkill00"},
    ]
    summary = build_summary(result, questions)
    assert len(summary["lines"]) == 5
    assert len(summary["text"].split("\n")) == 5
    assert all("\r" not in line and "\u2028" not in line and "\u2029" not in line and "\x00" not in line for line in summary["lines"])
    assert not summary["text"].endswith("\n")


def test_summary_is_server_built_deterministic_text() -> None:
    resume = "Built a Python service that reduced reporting time by 30%."
    one = analyze(resume, "Required: Python, SQL", "txt")
    two = analyze(resume, "Required: Python, SQL", "txt")
    assert one["summary"] == two["summary"]
    assert one["summary"]["text"] == "\n".join(one["summary"]["lines"])
