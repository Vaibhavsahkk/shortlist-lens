# Requirements analysis

Before writing code I broke the take-home brief down into what a recruiter must be able to do, what the app must handle, and what I could reasonably leave out of a first version. These notes are a summary of that reading, not a copy of the brief.

## The problem

A recruiter uploads one candidate resume as a PDF or plain text file and pastes a job description. The app should compare the two and return:

- an honest match score;
- the skills from the JD that are actually matched;
- the skills that are missing from the resume;
- three specific screening questions based on those gaps or on claims in the resume;
- a short shareable summary that can be copied or downloaded.

The matching should be useful on messy files and should not make up a result when the input cannot be read.

## Acceptance criteria in practical terms

| Area | What it means in the product |
|---|---|
| Resume and JD input | Read a real text-layer PDF and a normal text file. Accept a pasted JD. An empty file, scanned PDF, corrupt file or unsupported input should give a clear message without crashing or showing a partial result. |
| Score and gaps | Show one clear score out of 100 that is computed from the current inputs. Matched and missing skills must be separate, named lists. No made-up numbers or vague paragraph in place of the lists. |
| Screening questions | Return exactly three questions. Each must point to a missing JD skill or a genuine claim from this candidate's resume. They should change when the resume or gaps change. |
| Export and no-key use | Produce a literal five-line summary with both Copy and Download. The default path should work with free/open-source tools only and without an API key. |
| Extra care | Add something beyond a bare upload-to-score flow. Clear scoring logic, evidence supporting each match, thoughtful validation and self-made test data fit this well. |

## Deliverables

1. A working prototype that runs from the submitted folder.
2. A short demo recording (around two minutes) showing a normal run and at least one edge case.
3. A README and a repository containing the app, instructions and test data.
4. A short write-up of how the problem was approached, which edge cases were tested, and what would be built next.

## Constraints and guidance

- Use open-source or free-tier tools. No paid API or licence should be required to run the prototype.
- Streamlit was given as an example, not a requirement. Any web framework was allowed.
- Muster messy PDFs: real resumes are not clean text files.
- Keep the scope focused. A smaller prototype that works end to end is more useful than a half-finished collection of features.
- Create realistic test data. It must be synthetic, not copied from real candidates or clients.

## What was not required

The brief did not mandate OCR for scanned PDFs, an LLM in the request path, RAG, an agent framework, a database, user accounts, persistent history, DOCX uploads or live hosting. It also did not prescribe a particular scoring formula or UI design. I treated those as choices to make only where they helped the prototype.

## Choices made from these requirements

- **Local deterministic matching** for the default path: no key, repeatable results, clear arithmetic and easy automated tests.
- **A curated skill vocabulary** instead of open-ended semantic matching. It makes each match explainable and each gap testable, even though vocabulary coverage is limited.
- **Weighted coverage:** Required skills count 1.0 and Preferred skills count 0.5. Matched and Missing form a clean split of the recognised JD skills.
- **Visible evidence:** each match shows the resume line used as support and whether it came from a project/experience line or only a skills-list mention.
- **Plain validation states:** scanned, encrypted, empty, corrupt and binary inputs are explained, not guessed at. A JD with no recognised skill is not given a fake zero.
- **Grounded questions only:** if every skill is matched and there is no real claim to ask about, the app returns a clear “not enough evidence for questions” error instead of generic filler.
- **Synthetic fixtures** that vary strength, format and label style, plus raw-byte fixtures for malformed files.
- **FastAPI with a small HTML/CSS/JS front end**, which gave direct control over the accessible result page and made the browser flows testable.

The detailed design decisions and bugs found while building are in [design-notes.md](design-notes.md). The test commands and observed results are in [test-log.md](test-log.md).
