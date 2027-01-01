from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


@pytest.fixture()
def tracked_page(browser, live_server):
    context = browser.new_context(viewport={"width": 1440, "height": 1000}, accept_downloads=True)
    context.grant_permissions(["clipboard-read", "clipboard-write"], origin=live_server)
    page = context.new_page()
    errors: list[str] = []
    requests: list[str] = []
    page.on("pageerror", lambda exc: errors.append("pageerror: " + str(exc)))
    page.on(
        "console",
        lambda msg: errors.append("console." + msg.type + ": " + msg.text)
        if msg.type == "error" and not msg.text.startswith("Failed to load resource:")
        else None,
    )
    page.on("request", lambda req: requests.append(req.url))
    yield page, errors, requests, context
    context.close()


def upload_resume(page, data_dir: Path, name: str) -> None:
    page.set_input_files("#resume-input", str(data_dir / "resumes" / name))


def fill_jd(page, data_dir: Path, name: str) -> str:
    text = (data_dir / "jds" / name).read_text(encoding="utf-8")
    page.fill("#jd-input", text)
    return text


def submit_and_wait(page) -> None:
    page.click("#analyze-btn")
    page.wait_for_selector("#results:not([hidden])", timeout=12000)
    page.wait_for_selector("#loading-state", state="hidden", timeout=12000)


def summary_lines(page) -> list[str]:
    return page.locator("#summary-output").text_content().split("\n")


def test_normal_pdf_run_score_evidence_questions_and_export(tracked_page, live_server, data_dir, project_root) -> None:
    page, errors, requests, _context = tracked_page
    response = page.goto(live_server, wait_until="networkidle")
    assert response.status == 200
    assert "Shortlist Lens" in page.title()
    expect(page.locator("#empty-state")).to_be_visible()
    expect(page.locator("#results")).to_be_hidden()

    upload_resume(page, data_dir, "rohan_verma_fde.pdf")
    expect(page.locator("#file-name")).to_have_text("rohan_verma_fde.pdf")
    expect(page.locator("#file-selected")).to_be_visible()
    expect(page.locator(".file-badge")).to_have_text("PDF")
    assert "ready to analyse" in page.locator("#file-size").inner_text()
    jd_text = fill_jd(page, data_dir, "jd_ai_solutions_engineer.md")
    assert page.locator("#jd-counter").inner_text() == f"{len(jd_text.strip()):,} / 20,000"
    expect(page.locator("#empty-state")).to_be_visible()

    submit_and_wait(page)
    expect(page.locator("#empty-state")).to_be_hidden()
    expect(page.locator(".score-value")).to_have_text("75.0")
    expect(page.locator(".band-badge")).to_contain_text("Moderate fit")
    expect(page.locator(".band-title")).to_have_text("A promising, partial match.")
    formula = norm(page.locator(".formula-pill").text_content() or "")
    assert formula == "100 × 6.0 earned ÷ 8.0 available = 75.0"
    score_sentence = page.locator(".score-sentence").inner_text()
    assert "7 of 10 recognised JD skills" in score_sentence
    assert "3 gaps to probe" in score_sentence
    assert page.locator(".context-pill").first.inner_text() == "Resume: rohan_verma_fde.pdf"
    assert "PDF · 10 JD skills recognised" in page.locator(".context-pill.mint").inner_text()

    matched_names = page.locator(".matched-card .skill-name").all_inner_texts()
    assert matched_names == ["Python", "REST APIs", "JSON", "SQL", "LLMs", "Docker", "Git"]
    gap_names = page.locator(".gaps-card .skill-name").all_inner_texts()
    assert gap_names == ["Prompt Engineering", "RAG", "AI Agents"]
    assert set(matched_names).isdisjoint(gap_names)
    assert page.locator(".matched-card .count-badge").inner_text() == "7"
    assert page.locator(".gaps-card .count-badge").inner_text() == "3"

    # Every matched skill shows a non-empty receipt and a kind; both sections are visibly distinct.
    snippets = page.locator(".evidence-snippet").all_inner_texts()
    assert len(snippets) == 7 and all(len(snippet) > 12 for snippet in snippets)
    assert any("Built Python scripts over PostgreSQL" in snippet for snippet in snippets)
    matched_card_border = page.locator(".matched-card").evaluate("el => getComputedStyle(el).borderTopColor")
    gaps_card_border = page.locator(".gaps-card").evaluate("el => getComputedStyle(el).borderTopColor")
    assert matched_card_border != gaps_card_border
    assert "Experience-backed" in page.locator(".matched-card .kind-badge").first.text_content()
    assert page.locator(".priority-badge.high").count() == 1
    assert page.locator(".priority-badge.medium").count() == 2

    # Exactly three tailored questions, each visibly annotated with target and rationale.
    assert page.locator(".question-item").count() == 3
    assert page.locator(".q-tag").all_text_contents() == ["Required gap", "Preferred gap", "Preferred gap"]
    targets = page.locator(".q-target").all_inner_texts()
    assert targets == [
        "Target skill: Prompt Engineering",
        "Target skill: RAG",
        "Target skill: AI Agents",
    ]
    question_texts = page.locator(".question-text").all_inner_texts()
    assert all(text.endswith("?") for text in question_texts)
    assert "prompt engineering" in question_texts[0].lower()
    assert "retrieval-augmented generation" in question_texts[1].lower()
    assert page.locator(".question-rationale").count() == 3

    lines = summary_lines(page)
    assert len(lines) == 5
    assert lines[0] == "Shortlist Lens — Match score: 75.0/100 (Moderate fit); 7 matched, 3 gaps across 10 JD skills."
    assert lines[1].startswith("Matched skills: Python (required), REST APIs (required)")
    assert lines[2] == "Gap skills: Prompt Engineering (required), RAG (preferred), AI Agents (preferred)."
    assert lines[3] == "Screening focus: Prompt Engineering (required gap); RAG (preferred gap); AI Agents (preferred gap)."
    assert "5 of 6 required skills evidenced; 2 of 4 preferred skills evidenced" in lines[4]
    assert not page.locator("#summary-output").inner_text().endswith("\n")
    expect(page.locator("#copy-summary")).to_be_enabled()
    expect(page.locator("#download-summary")).to_be_enabled()

    # Ledger starts closed, opens on click, and explains the exact runtime arithmetic.
    expect(page.locator("#ledger-panel")).to_be_hidden()
    assert page.locator("#ledger-toggle").get_attribute("aria-expanded") == "false"
    page.click("#ledger-toggle")
    expect(page.locator("#ledger-panel")).to_be_visible()
    assert page.locator("#ledger-toggle").get_attribute("aria-expanded") == "true"
    assert "Hide scoring details" in page.locator("#ledger-toggle").inner_text()
    ledger_text = norm(page.locator("#ledger-panel").text_content() or "")
    assert "100 × 6.0 earned ÷ 8.0 available = 75.0" in ledger_text
    assert "Required: 5 of 6 evidenced" in ledger_text
    assert "Preferred: 2 of 4 evidenced" in ledger_text
    assert "not a hiring prediction" in ledger_text
    assert page.locator(".ledger-progress").evaluate("el => el.value") == 75.0

    # No runtime network calls outside the local app, no console/page errors.
    external = [url for url in requests if not url.startswith(live_server)]
    assert external == [], external
    assert errors == [], errors

    screenshots = project_root / "docs" / "screenshots"
    screenshots.mkdir(parents=True, exist_ok=True)
    page.wait_for_timeout(800)
    page.screenshot(path=str(screenshots / "full-report.png"), full_page=True)
    assert (screenshots / "full-report.png").stat().st_size > 20_000
    # README hero: collapse the ledger and capture only the result header,
    # score card and top of the evidence panels in a 1440x1000 viewport.
    page.click("#ledger-toggle")
    page.locator("#results").evaluate("el => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 14)")
    page.wait_for_timeout(350)
    page.screenshot(path=str(screenshots / "desktop-results.png"), full_page=False)
    assert (screenshots / "desktop-results.png").stat().st_size > 20_000


def test_normal_txt_copy_download_and_rerun(tracked_page, live_server, data_dir, project_root) -> None:
    page, errors, requests, context = tracked_page
    page.goto(live_server, wait_until="networkidle")
    page.screenshot(path=str((project_root / "docs" / "screenshots").mkdir(parents=True, exist_ok=True) or project_root / "docs" / "screenshots" / "landing.png"), full_page=True)
    upload_resume(page, data_dir, "aisha_khan_ai_builder.txt")
    expect(page.locator(".file-badge")).to_have_text("TXT")
    jd = fill_jd(page, data_dir, "jd_ai_solutions_engineer.md")
    assert page.locator("#jd-counter").inner_text() == f"{len(jd.strip()):,} / 20,000"
    submit_and_wait(page)

    expect(page.locator(".score-value")).to_have_text("93.8")
    expect(page.locator(".band-badge")).to_contain_text("Strong fit")
    assert page.locator(".matched-card .count-badge").inner_text() == "9"
    assert page.locator(".gaps-card .count-badge").inner_text() == "1"
    assert page.locator(".gaps-card .skill-name").all_inner_texts() == ["Docker"]
    assert page.locator(".q-tag").all_text_contents() == ["Preferred gap", "Resume claim", "Resume claim"]
    q_targets = page.locator(".q-target").all_inner_texts()
    assert q_targets[0] == "Target skill: Docker"
    assert "Built a practical AI workflow in Python" in q_targets[1]
    assert "Created reusable evaluation checklists for LLM" in q_targets[2]
    q_texts = page.locator(".question-text").all_inner_texts()
    assert all("?" in text for text in q_texts)
    assert "Docker" in q_texts[0]
    assert "Built a practical AI workflow in Python" in q_texts[1]
    assert "Created reusable evaluation checklists" in q_texts[2]
    assert "achievement line" in page.locator(".question-rationale").nth(1).inner_text()
    assert "achievement line" in page.locator(".question-rationale").nth(2).inner_text()
    assert "Docker" not in page.locator(".matched-card .skill-name").all_inner_texts()

    lines = summary_lines(page)
    assert len(lines) == 5
    assert lines[0].startswith("Shortlist Lens — Match score: 93.8/100 (Strong fit)")
    assert lines[2] == "Gap skills: Docker (preferred)."
    assert "(+3 more)." in lines[1]
    summary_text = page.locator("#summary-output").text_content()
    assert "\n".join(lines) == summary_text
    assert not summary_text.endswith("\n")

    # Copy puts the exact five-line summary on the real clipboard.
    page.click("#copy-summary")
    expect(page.locator("#export-status")).to_contain_text("Copied")
    clipboard = page.evaluate("navigator.clipboard.readText()")
    # Windows may expose clipboard line breaks as CRLF; the copy contains the
    # complete summary with exactly five logical lines and no extra text.
    assert clipboard.replace("\r\n", "\n") == summary_text
    assert len(clipboard.splitlines()) == 5
    expect(page.locator("#copy-summary")).to_have_text("Copied ✓")

    # Download yields the exact same UTF-8 bytes, five physical lines and no trailing newline.
    with page.expect_download(timeout=8000) as download_info:
        page.click("#download-summary")
    download = download_info.value
    assert download.suggested_filename == "shortlist-lens-summary.txt"
    path = download.path()
    assert path is not None
    downloaded = Path(path).read_bytes()
    assert downloaded.decode("utf-8") == summary_text
    assert downloaded == summary_text.encode("utf-8")
    assert len(downloaded.decode("utf-8").split("\n")) == 5
    assert not downloaded.endswith(b"\n")
    expect(page.locator("#export-status")).to_contain_text("Downloaded shortlist-lens-summary.txt")

    # A second candidate updates score, gaps, questions and summary on the same page.
    upload_resume(page, data_dir, "sofia_alvarez_backend.txt")
    fill_jd(page, data_dir, "jd_ai_solutions_engineer.md")
    page.click("#analyze-btn")
    expect(page.locator(".score-value")).to_have_text("50.0", timeout=12000)
    expect(page.locator(".band-badge")).to_contain_text("Partial fit")
    assert page.locator(".gaps-card .skill-name").all_inner_texts() == ["Python", "LLMs", "Prompt Engineering", "RAG", "AI Agents"]
    assert page.locator(".q-tag").all_text_contents() == ["Required gap", "Required gap", "Required gap"]
    assert page.locator(".q-target").all_inner_texts() == ["Target skill: Python", "Target skill: LLMs", "Target skill: Prompt Engineering"]
    new_lines = summary_lines(page)
    assert len(new_lines) == 5
    assert new_lines[0].startswith("Shortlist Lens — Match score: 50.0/100 (Partial fit)")
    assert "Python (required gap)" in new_lines[3]
    assert new_lines != lines
    expect(page.locator("#export-status")).to_have_text("")
    expect(page.locator("#copy-summary")).to_have_text("Copy summary")

    external = [url for url in requests if not url.startswith(live_server)]
    assert external == [], external
    assert errors == [], errors
    page.wait_for_timeout(800)
    page.screenshot(path=str(project_root / "docs" / "screenshots" / "desktop-weak-match.png"), full_page=True)
    assert (project_root / "docs" / "screenshots" / "landing.png").stat().st_size > 20_000


def test_edge_cases_and_same_session_recovery(tracked_page, live_server, data_dir) -> None:
    page, errors, _requests, _context = tracked_page
    page.goto(live_server, wait_until="networkidle")
    posts = []
    page.on("request", lambda req: posts.append(req.url) if req.method == "POST" and req.url.endswith("/api/analyze") else None)
    valid_jd = (data_dir / "jds" / "jd_ai_solutions_engineer.md").read_text(encoding="utf-8")

    # Establish a successful dashboard first, to prove stale results are removed on later errors.
    upload_resume(page, data_dir, "aisha_khan_ai_builder.txt")
    page.fill("#jd-input", valid_jd)
    submit_and_wait(page)
    expect(page.locator("#copy-summary")).to_be_visible()
    assert len(posts) == 1

    scanned = data_dir / "edge" / "scanned_resume.pdf"
    page.set_input_files("#resume-input", str(scanned))
    page.click("#analyze-btn")
    expect(page.locator("#resume-error")).to_be_visible()
    assert "little or no extractable text" in page.locator("#resume-error").inner_text()
    assert "OCR" in page.locator("#resume-error").inner_text()
    expect(page.locator("#results")).to_be_hidden()
    expect(page.locator("#empty-state")).to_be_visible()
    assert page.locator("#copy-summary").count() == 0
    assert page.locator("#download-summary").count() == 0
    assert page.locator("#resume-input").get_attribute("aria-invalid") == "true"
    assert len(posts) == 2
    assert errors == []

    corrupt = data_dir / "edge" / "corrupt_resume.pdf"
    page.set_input_files("#resume-input", str(corrupt))
    expect(page.locator("#resume-error")).to_be_hidden()  # choosing a new file clears the old message
    page.click("#analyze-btn")
    expect(page.locator("#resume-error")).to_be_visible()
    assert "couldn't open this pdf" in page.locator("#resume-error").inner_text().lower()
    expect(page.locator("#results")).to_be_hidden()
    assert len(posts) == 3

    page.set_input_files("#resume-input", str(data_dir / "edge" / "masqueraded.pdf"))
    page.click("#analyze-btn")
    expect(page.locator("#resume-error")).to_be_visible()
    assert "couldn't open this pdf" in page.locator("#resume-error").inner_text().lower()
    assert len(posts) == 4

    page.set_input_files("#resume-input", str(data_dir / "edge" / "encrypted_resume.pdf"))
    page.click("#analyze-btn")
    expect(page.locator("#resume-error")).to_be_visible()
    assert "password-protected" in page.locator("#resume-error").inner_text()
    assert len(posts) == 5

    page.set_input_files("#resume-input", str(data_dir / "edge" / "binary_resume.txt"))
    page.click("#analyze-btn")
    expect(page.locator("#resume-error")).to_be_visible()
    assert "readable plain text" in page.locator("#resume-error").inner_text()
    assert len(posts) == 6

    # Client-side guards reject without any API call.
    page.set_input_files("#resume-input", str(data_dir / "edge" / "empty_resume.txt"))
    page.click("#analyze-btn")
    expect(page.locator("#resume-error")).to_be_visible()
    assert "empty" in page.locator("#resume-error").inner_text().lower()
    assert len(posts) == 6

    page.set_input_files("#resume-input", str(data_dir / "edge" / "not_a_resume.docx"))
    page.click("#analyze-btn")
    expect(page.locator("#resume-error")).to_be_visible()
    assert "isn't supported" in page.locator("#resume-error").inner_text()
    assert len(posts) == 6
    assert page.locator("#resume-error").get_attribute("role") == "alert"

    # The same page still recovers with a valid resume and all outputs come back.
    upload_resume(page, data_dir, "rohan_verma_fde.pdf")
    page.click("#analyze-btn")
    page.wait_for_selector("#results:not([hidden])", timeout=12000)
    expect(page.locator(".score-value")).to_have_text("75.0")
    assert page.locator(".question-item").count() == 3
    assert len(summary_lines(page)) == 5
    expect(page.locator("#copy-summary")).to_be_enabled()
    expect(page.locator("#download-summary")).to_be_enabled()
    assert len(posts) == 7
    assert errors == []

    # A later valid run's copy still works after errors/recovery.
    page.click("#copy-summary")
    expect(page.locator("#export-status")).to_contain_text("Copied")
    assert page.evaluate("navigator.clipboard.readText()").replace("\r\n", "\n") == page.locator("#summary-output").text_content()


def test_blank_and_oversize_jd_are_validated_and_recover(tracked_page, live_server, data_dir) -> None:
    page, errors, _requests, _context = tracked_page
    page.goto(live_server, wait_until="networkidle")
    posts = []
    page.on("request", lambda req: posts.append(req.url) if req.method == "POST" and req.url.endswith("/api/analyze") else None)
    upload_resume(page, data_dir, "rohan_verma_fde.pdf")
    page.click("#analyze-btn")
    expect(page.locator("#jd-error")).to_be_visible()
    assert "Paste a job description" in page.locator("#jd-error").inner_text()
    assert page.locator("#jd-input").get_attribute("aria-invalid") == "true"
    assert page.locator("#jd-input").evaluate("el => el === document.activeElement")
    assert posts == []
    expect(page.locator("#results")).to_be_hidden()

    page.fill("#jd-input", "   \n\t  ")
    expect(page.locator("#jd-error")).to_be_hidden()
    page.click("#analyze-btn")
    expect(page.locator("#jd-error")).to_be_visible()
    assert posts == []
    assert page.locator("#jd-counter").inner_text() == "0 / 20,000"

    page.fill("#jd-input", "Python " + ("x" * 20_000))
    assert page.locator("#jd-counter").inner_text() == "20,007 / 20,000"
    assert "is-over" in (page.locator("#jd-counter").get_attribute("class") or "")
    page.click("#analyze-btn")
    expect(page.locator("#jd-error")).to_be_visible()
    assert "longer than 20,000 characters" in page.locator("#jd-error").inner_text()
    assert posts == []

    page.fill("#jd-input", "Required: Python, SQL\nPreferred: Docker")
    expect(page.locator("#jd-error")).to_be_hidden()
    page.click("#analyze-btn")
    page.wait_for_selector("#results:not([hidden])", timeout=12000)
    expect(page.locator(".score-value")).to_have_text("100.0")
    assert page.locator(".gaps-card .skill-name").all_inner_texts() == []
    assert "No gaps identified" in page.locator(".gaps-card .empty-list").inner_text()
    assert page.locator(".q-tag").all_text_contents() == ["Resume claim", "Resume claim", "Resume claim"]
    assert len(summary_lines(page)) == 5
    assert len(posts) == 1
    assert errors == []


def test_xss_probe_renders_as_literal_text_no_execution(tracked_page, live_server) -> None:
    page, errors, _requests, _context = tracked_page
    dialogs = []
    page.on("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.dismiss()))
    page.goto(live_server, wait_until="networkidle")
    payload = (
        "PROJECTS\n"
        "Built a Python reporting tool <img src=x onerror=\"window.__xsstest=1\"> that reduced manual checks by 40%.\n"
    )
    page.set_input_files(
        "#resume-input",
        {"name": "xss_probe.txt", "mimeType": "text/plain", "buffer": payload.encode("utf-8")},
    )
    page.fill("#jd-input", "Required: Python, SQL")
    submit_and_wait(page)
    assert page.evaluate("typeof window.__xsstest") == "undefined"
    assert page.locator("#results img").count() == 0
    assert page.locator("#results script").count() == 0
    text = page.locator("#results").inner_text()
    assert "<img src=x onerror=" in text
    assert page.locator(".question-item").count() == 3
    assert any("Built a Python reporting tool <img" in target for target in page.locator(".q-target").all_inner_texts())
    assert dialogs == []
    assert errors == []


def test_keyboard_focus_and_submit_path(tracked_page, live_server, data_dir) -> None:
    page, errors, _requests, _context = tracked_page
    page.goto(live_server, wait_until="networkidle")
    assert page.get_by_label("Job description").count() == 1
    assert page.get_by_label("Candidate resume").count() == 1
    upload_resume(page, data_dir, "rohan_verma_fde.pdf")
    fill_jd(page, data_dir, "jd_ai_solutions_engineer.md")
    page.locator("#jd-input").focus()
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement && document.activeElement.id") == "analyze-btn"
    outline = page.locator("#analyze-btn").evaluate("el => ({style: getComputedStyle(el).outlineStyle, width: getComputedStyle(el).outlineWidth})")
    assert outline["style"] != "none" and outline["width"] != "0px"
    page.keyboard.press("Enter")
    page.wait_for_selector("#results:not([hidden])", timeout=12000)
    expect(page.locator(".score-value")).to_have_text("75.0")
    page.locator("#ledger-toggle").focus()
    page.keyboard.press("Enter")
    expect(page.locator("#ledger-panel")).to_be_visible()
    assert page.locator("#copy-summary").evaluate("el => el.tagName") == "BUTTON"
    assert page.locator("#download-summary").evaluate("el => el.tagName") == "BUTTON"
    assert errors == []


def test_clear_action_resets_form_and_results(tracked_page, live_server, data_dir) -> None:
    page, errors, _requests, _context = tracked_page
    page.goto(live_server, wait_until="networkidle")
    upload_resume(page, data_dir, "rohan_verma_fde.pdf")
    fill_jd(page, data_dir, "jd_unlabelled_core.txt")
    submit_and_wait(page)
    expect(page.locator(".score-value")).to_have_text("100.0")
    assert len(summary_lines(page)) == 5
    page.click("#clear-form")
    expect(page.locator("#results")).to_be_hidden()
    expect(page.locator("#empty-state")).to_be_visible()
    expect(page.locator("#file-selected")).to_be_hidden()
    assert page.locator("#jd-input").input_value() == ""
    assert page.locator("#jd-counter").inner_text() == "0 / 20,000"
    assert page.locator("#copy-summary").count() == 0
    expect(page.locator("#loading-state")).to_be_hidden()
    expect(page.locator("#analyze-btn")).to_be_enabled()
    assert errors == []


def test_mobile_layout_has_no_page_overflow(browser, live_server, data_dir, project_root) -> None:
    context = browser.new_context(viewport={"width": 375, "height": 812}, device_scale_factor=1, is_mobile=False)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(live_server, wait_until="networkidle")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    upload_resume(page, data_dir, "aisha_khan_ai_builder.txt")
    fill_jd(page, data_dir, "jd_ai_solutions_engineer.md")
    submit_and_wait(page)
    page.wait_for_timeout(750)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    boxes = page.evaluate(
        """
        () => {
          const selectors = ['.site-header','.hero','.workspace','.input-card','.result-top','.score-card','.evidence-card','.questions-card','.export-card','.site-footer'];
          const output = [];
          for (const selector of selectors) {
            for (const el of document.querySelectorAll(selector)) {
              const box = el.getBoundingClientRect();
              output.push({selector, left: box.left, right: box.right, width: box.width});
            }
          }
          return output;
        }
        """
    )
    assert boxes
    for box in boxes:
        assert box["left"] >= -1, box
        assert box["right"] <= 376, box
        assert box["width"] > 0, box
    assert page.locator(".question-item").count() == 3
    assert len(summary_lines(page)) == 5
    # Export buttons remain reachable and tappable on a narrow viewport.
    for button_id in ("copy-summary", "download-summary"):
        box = page.locator("#" + button_id).bounding_box()
        assert box is not None and box["x"] >= 0 and box["x"] + box["width"] <= 376
        assert box["height"] >= 40
    page.screenshot(path=str(project_root / "docs" / "screenshots" / "mobile-results.png"), full_page=True)
    assert (project_root / "docs" / "screenshots" / "mobile-results.png").stat().st_size > 20_000
    assert errors == []
    context.close()
