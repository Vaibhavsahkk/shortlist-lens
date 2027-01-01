# Verification log

These are the checks I ran on the submitted version. All candidate data used below is from the synthetic fixtures in `test_data/`.

## Environment

- Windows, Python 3.13.13
- Runtime: FastAPI 0.141.1, Uvicorn 0.49.0, python-multipart 0.0.32, PyMuPDF 1.26.3
- Tests: pytest 8.3.2, httpx 0.28.1, Playwright 1.60.0, ReportLab 5.0.0
- No API key or external model was configured.

## Automated tests

Run from the project root:

```powershell
python -m pytest -q --disable-warnings
```

Latest result on the final tree: **350 passed, 1 warning in 36.27 s**.

The warning is the third-party Starlette/httpx `TestClient` deprecation notice, not a failed test. The 350 tests are 342 fast engine/parser/API tests plus 8 Chromium end-to-end tests. The fast subset alone also passed:

```powershell
python -m pytest -q -m "not e2e"
```

The browser tests start their own Uvicorn server on a free loopback port. They use the same real app and fixtures but do not depend on a manually started server.

## Scoring checks

Expected scores were worked out from the JD labels and resume text before being pinned in tests.

| Resume | JD | Earned / available weight | Score | Band |
|---|---|---:|---:|---|
| Aisha Khan (TXT) | AI Solutions Engineer | 7.5 / 8.0 | 93.8 | Strong |
| Rohan Verma (2-page PDF) | AI Solutions Engineer | 6.0 / 8.0 | 75.0 | Moderate |
| Sofia Alvarez (TXT) | AI Solutions Engineer | 4.0 / 8.0 | 50.0 | Partial |
| Aisha Khan | Data Operations Analyst | 2.5 / 6.0 | 41.7 | Partial |
| Rohan Verma | Data Operations Analyst | 3.0 / 6.0 | 50.0 | Partial |
| Sofia Alvarez | Data Operations Analyst | 1.5 / 6.0 | 25.0 | Low |
| Aisha Khan | Unlabelled core JD | 4.0 / 6.0 | 66.7 | Moderate |
| Rohan Verma | Unlabelled core JD | 6.0 / 6.0 | 100.0 | Strong |
| Sofia Alvarez | Unlabelled core JD | 5.0 / 6.0 | 83.3 | Strong |

Additional scoring checks:

- Illustrative four-skill case: Python, SQL and REST APIs Required; Docker Preferred. Python, REST APIs and Docker match; SQL is missing. `2.5 / 3.5 × 100 = 71.4`, Moderate fit.
- Half-up tie: one earned half-unit out of 16 half-units is 6.25%, displayed as 6.3, not 6.2.
- Band edges tested at integer tenths: 39.9/40.0, 59.9/60.0, 79.9/80.0, 100.0.
- A resume with no recognised skill gives 0.0 and every JD skill as a gap. A perfect match with no claim returns `insufficient_evidence_for_questions` instead of generic questions.

## Input and API checks

| Input | Result |
|---|---|
| Genuine two-page PDF resume | 200; Rohan scores 75.0 with 7 matches, 3 gaps, 3 questions, 5 summary lines |
| Plain UTF-8 and UTF-16 text resumes | 200; parsed and scored, including BOM and CRLF variants |
| Zero-byte / whitespace-only resume | 422 `empty_resume`; client also blocks empty files before upload |
| Real image-only PDF (zero text characters) | 422 `scanned_pdf_no_text`; explains missing text layer and no OCR |
| Truncated PDF | 422 `invalid_pdf` |
| Plain text renamed `.pdf` | 422 `invalid_pdf` |
| Password-protected PDF | 422 `encrypted_pdf` |
| Binary/control-heavy `.txt` or invalid UTF-8 | 422 `unreadable_text` |
| Wrong extension such as `.docx` | 415 `unsupported_file_type`; client shows a field message |
| Resume over 5 MiB | 413 `resume_too_large` |
| PDF over 25 pages | 422 `pdf_too_many_pages`; a 25-page PDF is accepted |
| Blank/whitespace JD or over 20,000 trimmed characters | 422 `empty_jd`/`invalid_request` or 413 `jd_too_long`; browser validates the same limits before sending |
| JD with no recognised skill | 422 `no_skills_in_jd`; not scored as zero |
| Identical requests | Byte-identical JSON responses |

All error responses use the same `{"error":{"code","message","field"}}` shape. They do not include resume/JD text or stack traces.

## Browser checks

The 8 Playwright tests cover:

1. Normal PDF run: score, band, ledger, matched receipts, gaps, exactly three questions and five summary lines.
2. Normal TXT run: closing the result, copying to the real clipboard, downloading the `.txt`, then running a second candidate in the same page and seeing score, gaps, questions and summary update.
3. Error recovery: scanned, corrupt, masqueraded, encrypted, binary, empty and wrong-type files, followed by a valid rerun in the same page.
4. Blank and overlong JD validation, followed by a valid run.
5. A resume claim containing `<img src=x onerror="...">` is rendered as text, creates no element and executes no script.
6. Keyboard tabbing to the Analyse button, visible focus and Enter submission; keyboard opening of the ledger.
7. Clear resets the form, removes results/exports and leaves the app ready.
8. A 375×812 mobile viewport has no horizontal page overflow; cards and both export buttons stay inside the viewport.

For the copy/download check, the clipboard contained the complete summary in five logical lines. Windows exposes clipboard line endings as CRLF; the server text uses LF. The downloaded file was exactly the UTF-8 bytes of the server summary with LF separators and no trailing newline.

## Security and privacy checks

- `/api/health`, `/`, normal results and error responses carried CSP, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY` and the API responses used `Cache-Control: no-store`.
- `/docs`, `/redoc` and `/openapi.json` returned JSON 404.
- The dynamic front end uses `textContent` and DOM creation, with no raw `innerHTML`/script insertion.
- Normal browser tests made no requests outside the local app origin.
- A forced internal error returned safe JSON, logged only the exception class and still included the security headers. Health remained 200.

## Run from a clean environment

Using the documented `python -m venv .venv` path, installing only `requirements.txt`, and starting Uvicorn returned:

- `GET /api/health` → 200, version 1.0.0
- `POST /api/analyze` with Aisha's TXT resume and the AI JD → 200, 93.8 Strong fit, 9 matched, 1 gap, 3 questions, 5 summary lines

Installing `requirements-dev.txt` in the same environment and running the fast tests passed all 342. A separate fresh extraction of the release archive with a new environment also passed the complete 350-test suite.

## Demo file

`docs/demo/shortlist-lens-demo.mp4` was checked with ffprobe/ffmpeg:

- Duration: 119.234 seconds
- Video: H.264, 1440×900, yuv420p, 30 fps
- Audio: AAC, 44.1 kHz, mono; mean −20.7 dB, peak −3.2 dB
- Size: 7,833,564 bytes

Sample frames showed the filled input form, Aisha's 93.8 dashboard, ledger/receipts, three questions, the export panel, the scanned-PDF error with no result shown, and recovery with Rohan's 75.0 result.

## Release contents

The final archive was extracted outside the project and its files were compared with the repository. No virtual environment, cache, Git metadata or demo working files are included.
