# Shortlist Lens

A small web app that compares a candidate's resume with a job description and shows its work. Instead of returning only a match percentage, it lists which JD skills were found in the resume, which ones were not, the line from the resume used as evidence, three screening questions based on the gaps or claims, and a five-line summary that can be copied or downloaded.

**Repository:** https://github.com/Vaibhavsahkk/shortlist-lens

![Shortlist Lens results page](docs/screenshots/desktop-results.png)

## Demo

The two-minute walkthrough is here: [docs/demo/shortlist-lens-demo.mp4](docs/demo/shortlist-lens-demo.mp4)

It records a full run with a synthetic resume, then uploads a scanned PDF that has no text layer, and finally recovers by uploading a valid PDF in the same session. All names and resumes in the demo are made up. A written narration is in [docs/demo/narration.md](docs/demo/narration.md), and the recording checklist is in [docs/demo/shot-list.md](docs/demo/shot-list.md).

## How to run it

You need Python 3.11 or newer. I tested it on Python 3.13.13 on Windows. Installing the packages needs internet access the first time; running the app does not.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000.

On macOS or Linux, use `python3 -m venv .venv`, `. .venv/bin/activate`, then the same pip and uvicorn commands. `run.ps1` and `run.sh` are short wrappers around the uvicorn command. If PowerShell does not allow the activation script, start the venv interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

To try it immediately, upload `test_data/resumes/aisha_khan_ai_builder.txt` and paste `test_data/jds/jd_ai_solutions_engineer.md`. The result should be 93.8 out of 100, with Python, REST APIs, JSON, SQL, LLMs, Prompt Engineering, RAG, Git and AI Agents matched, and Docker missing. For the edge case, upload `test_data/edge/scanned_resume.pdf`. After that, `test_data/resumes/rohan_verma_fde.pdf` should give 75.0.

No API key or account is needed. I used FastAPI with a plain HTML, CSS and JavaScript frontend so I could keep the scoring and the interface easy to test. The matching runs locally in Python. There is no LLM in the request path.

## How I broke the problem down

I treated it as four separate parts rather than one big matching function.

**1. Getting useful text from real files.** PDFs and plain text files behave differently, and a PDF may be encrypted, damaged, empty, or just a scan with no text. I put all of that handling in `app/ingest.py`. A valid PDF or `.txt` is extracted into text. Empty files, scanned PDFs, corrupt files, files that are only pretending to be PDFs, binary text files and wrong extensions return clear messages. I did not add OCR; a scanned PDF is explained to the recruiter instead of being silently treated as an empty resume.

**2. Deciding what the JD is asking for.** A job description usually has Required and Preferred sections, but often it is just lines like `Required Skills: Python, SQL` or sentences like `Python is required and SQL is preferred`. `app/engine/jd.py` handles those forms. If a JD has no explicit Required label, unlabelled skills are treated as Required. If it has Preferred skills but no Required ones, the unlabelled skills become Required and the explicit Preferred skills stay Preferred. If no skill in the JD is recognised at all, the app says so instead of returning a meaningless zero.

**3. Scoring only what is written in the resume.** Required skills count once, Preferred skills count half. The score is the matched weight divided by the total JD weight, multiplied by 100 and rounded to one decimal place. Bands are Strong at 80 or above, Moderate from 60, Partial from 40, and Low below 40. Matched and Missing are always a clean split of the JD skills. The result shows the arithmetic, for example `100 × 7.5 ÷ 8.0 = 93.8`, and each matched skill has the resume line that supports it. I also mark evidence as “Experience-backed” or “Mention only”, but that is only based on where it appears on the page, not a judgment of how good the candidate is.

**4. Turning the result into something a recruiter can use.** The three questions come only from missing skills or from a real claim in the resume. For example, if Docker is missing, the question asks how Aisha would package an app and its dependencies. If a resume says she built a RAG assistant, the question quotes that line and asks what she personally did and how she checked it. This order is intentional: missing required skills first, then missing preferred skills, then project claims. If every skill matches and there is not a single project claim to ask about, the app returns a clear error instead of inventing questions.

The summary is built on the server as exactly five lines: score, matched skills, gaps, screening focus and a short evidence note. The screen uses the same text as Copy and Download, so there is no separate wording that can drift.

## Score details

- Required skill weight: **1.0**
- Preferred skill weight: **0.5**
- Formula: `round_half_up(100 × earned weight ÷ total JD weight, 1)`
- Bands: **Strong** 80–100, **Moderate** 60–79.9, **Partial** 40–59.9, **Low** below 40.
- The JD and resume are compared only on a fixed vocabulary of 46 skills in `app/engine/taxonomy.py`, covering programming languages, web/API tools, data, LLM/agent skills and engineering tools.
- Short names like R, Go and C are matched only in a skills list or a clear phrase such as “R programming” or “Golang”. This avoids counting “Go-getter” as Go or “Vitamin C” as C.
- Java does not match JavaScript. SQL does not match inside NoSQL, although PostgreSQL, MySQL and similar relational engines are treated as SQL evidence on purpose. GitHub Actions counts toward CI/CD, not GitHub.

The full set of expected scores for the synthetic resumes and JDs is in [test_data/manifest.md](test_data/manifest.md). It includes nine resume/JD combinations, from 25.0 up to 100.0.

## Edge cases I tested

These are covered by the automated tests, and the scanned PDF is also in the demo.

| Input | What happens |
|---|---|
| Normal PDF with a text layer | Extracted and scored. Rohan Verma's two-page PDF gets 75.0 on the AI Solutions Engineer JD. |
| Normal `.txt` resume | Parsed and scored. Aisha gets 93.8 on the same JD. |
| Zero-byte or whitespace-only resume | Stopped before upload with a field message; the API also returns `empty_resume` if called directly. |
| Scanned/image-only PDF | `scanned_pdf_no_text`. The message says there is little or no extractable text and that OCR is not used. Previous results and export buttons are removed. |
| Corrupt or truncated PDF | `invalid_pdf`, with a plain message and no traceback. |
| Text file renamed to `.pdf` | Treated as invalid PDF, not as text. |
| Password-protected PDF | `encrypted_pdf`, asking for a new export without a password or a `.txt`. |
| Binary/control-heavy `.txt` | `unreadable_text`. Nothing from the file is echoed back. |
| Wrong extension such as `.docx` | Client message; API returns `415 unsupported_file_type`. |
| Resume over 5 MB or PDF over 25 pages | `resume_too_large` or `pdf_too_many_pages`. A 25-page PDF is accepted. |
| Blank JD or JD over 20,000 characters | Stopped in the browser with an inline error. The server checks the same limits as well. |
| Very long JD | Counter turns red and the form explains the 20,000-character limit. |
| JD with no recognised skills | `no_skills_in_jd`, rather than a fake zero. |
| Every JD skill matched but no project claim | `insufficient_evidence_for_questions`, rather than three generic questions. |
| Resume with no recognised skills | Valid 0.0 score, every JD skill shown as a gap. |
| HTML-looking text in a resume | Shown as plain text. A test puts an `<img onerror>` string in a claim and confirms it is not executed. |
| Error followed by a valid file | Works in the same session; results and exports come back. |
| Clipboard and download | Copy puts all five lines on the real clipboard. Download saves exactly the server text as UTF-8 with LF line endings and no extra trailing newline. |
| Mobile width | Checked at 375 px. No horizontal page overflow and the buttons remain inside the viewport. |

There are also tests for the JD label rules, semicolons, coordinated lists, soft-skill bullets, the half-up rounding tie, band boundaries, evidence snippets, question targeting, summary truncation and security headers. The final count is **350 passing tests**.

## Tests

The browser tests need Playwright's Chromium once:

```powershell
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest -q
```

That runs the 342 engine/parser/API tests and 8 Chromium tests against a real local server. For only the fast ones:

```powershell
python -m pytest -q -m "not e2e"
```

The browser tests launch their own uvicorn process on a free port. They check the normal PDF and TXT runs, copy and download, the error cases, recovery in the same page, the script-injection probe, keyboard use, Clear, and the mobile layout.

## Test data

All resumes and JDs in `test_data/` are written by hand for this project. Names, phone numbers, companies and project details are fictional. Emails use `example.com`. I did not use any real candidate resumes or client data.

The three resumes are:

- **Aisha Khan**, an early-career AI builder with Python, REST APIs, SQL, LLM and RAG project claims. Her strongest result is 93.8 on the AI Solutions Engineer JD, with Docker missing.
- **Rohan Verma**, a support engineer with Python, SQL, REST APIs, Docker, Git and some LLM support experience. His resume is a genuine two-page PDF generated for the fixtures, so it tests actual PDF extraction. He gets 75.0 on the AI JD, with Prompt Engineering, RAG and AI Agents missing.
- **Sofia Alvarez**, a Java and backend engineer. She has SQL, REST APIs, Docker and Git but no Python or LLM work, so she scores 50.0 on the AI JD. This also checks that Java is not counted as JavaScript.

There are three JDs: one with Required/Preferred headings, one with `Required qualifications:` style labels, and one plain paragraph with no labels. Edge files under `test_data/edge/` include an empty file, a whitespace-only file, an image-only scanned PDF, a truncated PDF, a plain text file renamed `.pdf`, an encrypted PDF, a binary text file and an unsupported `.docx`.

The fixtures can be rebuilt with `python scripts/make_fixtures.py`. The expected numbers and the list of files are in [test_data/manifest.md](test_data/manifest.md).

## Known limitations

This is a prototype using a fixed skill list, so it will miss skills outside those 46 entries and it does not understand synonyms outside the alias list. It reads text literally: “no Python experience” still contains the word Python. “Python or JavaScript” counts both skills instead of treating them as alternatives. “Experience-backed” is only a page-position hint, not an assessment of ability. It does not score seniority, education quality, time in a role or soft skills, and it is not meant to make a hiring decision. Those limitations are part of why the result shows its evidence instead of only showing a score.

Scanned PDFs are detected but not OCRed. The matching is not an LLM, so a semantically similar phrase with completely different wording will not be recognised unless it is in the vocabulary.

## What I'd build next

1. Add OCR as an optional fallback for scanned PDFs, while keeping the current warning when no text can be read confidently.
2. Let the recruiter edit the extracted JD skills before scoring, and group “or” alternatives and negation properly. That would fix the main failure modes of a keyword matcher.
3. Add optional per-role weights and a side-by-side view for a few candidates against the same JD.
4. Accept DOCX and grow the vocabulary with reviewed fixtures, while keeping name, gender and education signals out of the score.
5. If an LLM is added later, use it only to polish question wording or gap explanations, with the local score and evidence staying visible and a fallback when no key is available.

## Privacy and limits

The app does not save resumes or JDs to a database, browser storage or logs. Each request is handled in memory. FastAPI's multipart parser may briefly use an OS temp file for a larger upload, but the app does not copy uploads into the project or any datastore. Uploaded bytes are capped at 5 MB, PDFs at 25 pages and the JD at 20,000 trimmed characters.

All content under `app/static` is self-hosted. There are no CDN fonts, analytics or outbound API calls. Dynamic text is inserted using `textContent`, not raw HTML, and responses include a strict self-only Content-Security-Policy. Error responses return a small JSON envelope and never echo resume text or stack traces.

The documented command listens only on `127.0.0.1`. If this were put on a network for real use, it would need login, TLS, rate limiting and a privacy review for uploaded resumes.

## Notes and dependencies

The runtime packages are in [requirements.txt](requirements.txt): FastAPI, Uvicorn, python-multipart and PyMuPDF. Test and generation tools are in [requirements-dev.txt](requirements-dev.txt): pytest, httpx, Playwright and ReportLab.

PyMuPDF is AGPL-3.0. It is only used in `app/ingest.py`, so it can be swapped out if the project is ever used in a setting where that licence is a problem.

My rough work is kept in [docs/rough-work](docs/rough-work/): the [requirements analysis](docs/rough-work/requirements-analysis.md), [design and testing notes](docs/rough-work/design-notes.md) and [verification log](docs/rough-work/test-log.md).
