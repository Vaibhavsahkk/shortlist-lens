# Notes on design and testing

These are the short notes I kept while building Shortlist Lens. The README explains how to use the app; this page records a few decisions and bugs that are easy to forget later.

## Reading job descriptions

The hardest part was not the score formula, it was deciding which JD skills are Required and which are Preferred. Real descriptions mix headings, bullets, sentences and lists in the same paragraph. The parser therefore works line by line.

A line that starts with `Required`, `Preferred`, `Requirements:` and similar labels sets the state for the lines below it. A label can also carry skills on the same line, for example `Preferred: Docker, Kubernetes`. Inside an explicitly labelled section, the heading wins over wording in the bullet itself, so a line under Required stays Required even if it says “preferred”.

Unlabelled lines are split into smaller clauses at sentence boundaries, semicolons and coordinating words, but only where both sides have their own cue. That detail matters for sentences like `Python and SQL are required`: splitting after `and` would leave Python with no label. If no explicit Required skills exist, unlabelled skills are promoted to Required. If there is no label at all, every recognised skill is Required.

## Avoiding silly skill matches

The vocabulary is a fixed list, so the main risk is false confidence. A few examples I used as regression tests:

- `Java` must not be found inside `JavaScript` or `TypeScript`.
- `SQL` must not be found inside `NoSQL`. PostgreSQL, MySQL and similar engines count as SQL on purpose.
- `GitHub Actions` belongs to CI/CD, not to the GitHub skill.
- Bare `Go`, `R` and `C` are too ambiguous to match in normal prose. “Go-getter”, “Chess, Go and poker” and “Vitamin C, oranges” are not programming skills. Those names only count in a labelled skills list, a clear phrase such as `R programming` or `Golang`, or a line where other unambiguous technologies are present.

The trade-off is that some genuine mentions are missed. I preferred a miss in an ambiguous sentence over giving a candidate credit for a skill they did not list.

## What changed after testing

Several bugs only showed up when I tried inputs outside my first examples.

1. **Soft skills resetting a section.** A bullet such as “Excellent communication skills” under Required was first treated like a section heading. That cleared the state, so later skills on the next lines could be ignored. Bullets are now always content; only known neutral headings or clear title lines reset the state.
2. **Grouped lists in plain sentences.** `Python and SQL are required` originally left Python unlabelled because the cue appeared only at the end. The split rule now checks both sides of a conjunction before splitting.
3. **Semicolons without a space.** `Python required;SQL preferred` was being read as one clause and marked Required twice. Semicolons now always start a new clause.
4. **“Requirements analysis” is not a label.** After allowing `Requirements Python` as a required heading, bullet text such as “Requirements analysis and stakeholder communication” was sometimes treated as a label. The word only acts as a label on a real heading or when it directly introduces skill names.
5. **Rare title headings.** Headings like “What you'll bring to the team” or “Your skills and experience” used to inherit the previous Preferred state. The neutral-heading list and short title fallback were widened, with tests that soft-skill bullets remain content.
6. **Error headers.** Normal responses had the security headers, but the catch-all 500 response bypassed the middleware that added them. The error handler now sets the same headers directly.

## Scoring checks

Required skills use 1.0 weight and Preferred use 0.5. The code stores weights as integers in half-units, so there are no floating-point rounding surprises. The displayed score uses round-half-up to one decimal place. As a tie check, `E=1` and `T=16` half-units gives 6.25%, which becomes 6.3 rather than the 6.2 that round-half-to-even would produce.

Scores for the synthetic files are calculated by hand before being added to tests. For example, Aisha matches six Required skills and three of four Preferred skills against the AI JD: `(6 + 1.5) / (6 + 2) = 93.75`, displayed as 93.8. Rohan has five of six Required and two of four Preferred: `(5 + 1) / 8 = 75.0`. The test data was written after the rules, so it was possible to check the expected matches by reading the fixtures instead of simply copying whatever the code returned.

## Input handling

The ingestion code checks the file extension and actual bytes, not just the filename. A PDF has to start with a PDF signature and open with PyMuPDF. Password-protected files are identified before extraction. A file with too little text is reported as having little or no extractable text instead of being scored as an empty resume.

The tests include a real image-only PDF created by rendering a page and embedding it as a picture. It contains zero text characters. The corrupt fixture is a real truncated PDF, and the encrypted fixture really asks for a password. Text files are decoded as UTF-8 (with BOM support) or UTF-16; NUL bytes and control-heavy binary content are rejected.

Uploads are read with a hard byte cap. JD length is checked in the browser and again on the server. There are separate limits for PDF page count and resume byte size.

## Questions and summary

The question generator only accepts two kinds of target: a missing JD skill or a concrete line from the resume. It does not write questions about skills that are already matched. If every JD skill is matched and no genuine claim can be found, the API returns `insufficient_evidence_for_questions` rather than filling the screen with generic interview prompts.

Project claims must contain an action verb and either a technology or a measurable number. Job titles and company/date lines are skipped. Each question keeps the original wording; it only shortens at a word boundary with a visible ellipsis.

The five-line summary is built on the server from the same result object used by the UI. Lists are shortened only at complete item boundaries, and all whitespace or Unicode line separators inside quoted claims are collapsed to spaces. That means a resume line cannot create a sixth line in the export. The Copy button writes that exact string; Download writes the same UTF-8 text without a trailing newline.

## Checks before packaging

- The full suite runs with `python -m pytest -q`: **350 passed** (342 fast tests plus 8 Playwright tests against a real local server).
- The end-to-end tests cover normal PDF and TXT runs, the ledger and evidence tags, three questions, real clipboard copy, exact downloaded bytes, a second candidate changing the result, all error cases, recovery in the same page, the HTML-in-resume probe, keyboard submission, Clear and a 375 px layout.
- The app was installed and started from a new virtual environment with only the pinned runtime packages, and a normal request returned 93.8 with three questions and five summary lines.
- The demo is 119.23 seconds, H.264 1440×900 with AAC narrative audio. It shows the Aisha run, the scanned-PDF message and recovery with Rohan's genuine two-page PDF. The frames, voice track and action timing were checked after recording.
- The final archive was extracted separately and its files matched the repository. No Git metadata, virtual environment, cache or demo working folder is included in the ZIP.

## Things I deliberately left out

I did not add OCR, an LLM, accounts, a database or a hosted deployment. Each would have widened the scope of a prototype that was meant to be focused and easy to run without keys. The next steps in the README explain where they would fit later, starting with OCR and recruiter editing of extracted JD skills, since those address the biggest practical limitations of this version.
