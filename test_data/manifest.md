# Self-created test data

Every person, employer, project, metric, contact detail and scenario in this folder was invented for Shortlist Lens. Names are fictional; email addresses use the reserved `example.com` domain. No third-party resumes, scraped profiles, real client data or real candidate PII were used. The files can be regenerated with `python scripts/make_fixtures.py`.

## Resumes

| File | Format | Profile | What it exercises |
|---|---|---|---|
| `resumes/aisha_khan_ai_builder.txt` | UTF-8 plain text | Early-career AI builder with projects, measurable claims and a skills list. | Strong match; one preferred gap plus action-claim questions. |
| `resumes/rohan_verma_fde.pdf` | Genuine 2-page text-layer PDF (ReportLab) | Client-support engineer with reconciliation scripts, integrations and an LLM support-assistant evaluation. | Real PDF extraction, moderate match, required and preferred gaps, many experience claims. |
| `resumes/sofia_alvarez_backend.txt` | UTF-8 plain text | Java/backend engineer with SQL, REST APIs, JSON, Docker, Git and Linux. | Weaker contrast; proves Java is not treated as JavaScript or Python. |

## Job descriptions

| File | Label style | Skills recognised (hand-counted) |
|---|---|---|
| `jds/jd_ai_solutions_engineer.md` | Markdown headings plus explicit **Required skills** and **Preferred skills** sections. | Required: Python, REST APIs, JSON, SQL, LLMs, Prompt Engineering. Preferred: RAG, Docker, Git, AI Agents. |
| `jds/jd_data_operations_analyst.md` | Explicit **Required qualifications:** and **Preferred qualifications:** leading labels. | Required: SQL, Python, ETL, Data Modeling. Preferred: Postman, Cloud Platforms, Automation, Git. |
| `jds/jd_unlabelled_core.txt` | No headings or inline cues. | Python, SQL, REST APIs, Docker, Linux and Git are raw Core skills; with no explicit Required/Preferred label, all are promoted to Required. |

## Hand-derived results for the normal runs

Weights: Required = 1.0, Preferred = 0.5. Score = `100 × earned weight ÷ available weight`, rounded half-up to one decimal. Matched/gap lists below were checked by reading the fixture text against the frozen taxonomy and JD labels, not copied from program output.

| Resume | JD | Earned / available | Score | Band | Matched (JD order) | Gaps (JD order) |
|---|---|---:|---:|---|---|---|
| Aisha | AI Solutions Engineer | 7.5 / 8.0 | **93.8** | Strong fit | Python, REST APIs, JSON, SQL, LLMs, Prompt Engineering, RAG, Git, AI Agents | Docker |
| Rohan | AI Solutions Engineer | 6.0 / 8.0 | **75.0** | Moderate fit | Python, REST APIs, JSON, SQL, LLMs, Docker, Git | Prompt Engineering, RAG, AI Agents |
| Sofia | AI Solutions Engineer | 4.0 / 8.0 | **50.0** | Partial fit | REST APIs, JSON, SQL, Docker, Git | Python, LLMs, Prompt Engineering, RAG, AI Agents |
| Aisha | Data Operations Analyst | 2.5 / 6.0 | **41.7** | Partial fit | SQL, Python, Git | ETL, Data Modeling, Postman, Cloud Platforms, Automation |
| Rohan | Data Operations Analyst | 3.0 / 6.0 | **50.0** | Partial fit | SQL, Python, Postman, Git | ETL, Data Modeling, Cloud Platforms, Automation |
| Sofia | Data Operations Analyst | 1.5 / 6.0 | **25.0** | Low fit | SQL, Git | Python, ETL, Data Modeling, Postman, Cloud Platforms, Automation |
| Aisha | Unlabelled core JD | 4.0 / 6.0 | **66.7** | Moderate fit | Python, SQL, REST APIs, Git | Docker, Linux |
| Rohan | Unlabelled core JD | 6.0 / 6.0 | **100.0** | Strong fit | Python, SQL, REST APIs, Docker, Linux, Git | None — questions come from Rohan's verbatim claims |
| Sofia | Unlabelled core JD | 5.0 / 6.0 | **83.3** | Strong fit | SQL, REST APIs, Docker, Linux, Git | Python |

Why some values differ, briefly:

- Rohan's PDF lists Linux only in his skills line, so Linux is evidenced as **Mention only**. His other matched skills have project/experience receipts.
- Sofia lists PostgreSQL as well as SQL; SQL is one canonical skill. She has no Python or LLM evidence, so those required items remain gaps.
- Aisha mentions GitHub Actions, which counts toward CI/CD only. Git is evidenced separately by her Git workflows line. Neither CI/CD nor GitHub is requested by these JDs.
- The Data Operations JD uses its own required/preferred mix; scores are therefore not comparable across different JDs.

These nine pairs, the arithmetic, varying question sets and a perfect-match-with-claims case are pinned in `tests/`. The "perfect match but no claims" corner deliberately returns HTTP 422 `insufficient_evidence_for_questions` rather than inventing screening questions.

## Edge fixtures

| File | Scenario | Observed handling |
|---|---|---|
| `edge/empty_resume.txt` | Zero-byte upload. | Client guard before any API call; API also returns 422 `empty_resume` if called directly. |
| `edge/whitespace_resume.txt` | Newline/whitespace only. | 422 `empty_resume`; no fake score. |
| `edge/scanned_resume.pdf` | Genuine image-only PDF: a synthetic resume page rasterised and embedded as a picture, zero extractable text characters. | 422 `scanned_pdf_no_text`; plain message explains there is little or no extractable text and that OCR is not used. |
| `edge/corrupt_resume.pdf` | Valid PDF header followed by truncated/invalid body. | 422 `invalid_pdf`; no traceback; recovery works. |
| `edge/masqueraded.pdf` | Plain text renamed to `.pdf`. | 422 `invalid_pdf`; never silently parsed as text. |
| `edge/encrypted_resume.pdf` | Password-protected synthetic PDF. | 422 `encrypted_pdf`; asks for password removal or a `.txt`. |
| `edge/binary_resume.txt` | NUL bytes and non-text control data. | 422 `unreadable_text`; no leaked binary content. |
| `edge/not_a_resume.docx` | Unsupported extension. | 415 `unsupported_file_type` server-side; friendly client-side extension guard in the browser. |

Oversize uploads (>5 MiB), PDFs over 25 pages, overlong JDs (>20,000 trimmed characters), blank/whitespace JDs and unrecognisable-skill JDs are generated inside tests so the repository does not store needlessly large files. See the "Edge cases tested" table in the top-level README for the tested outcomes.
