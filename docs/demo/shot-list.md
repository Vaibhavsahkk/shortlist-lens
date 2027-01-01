# Demo shot list and reproducibility

**Recording:** `shortlist-lens-demo.mp4` · 1440×900 · H.264 (`yuv420p`) + AAC mono · narration by Microsoft Zira Desktop (Windows SAPI), rate +2. Only the fictional fixtures under `test_data/` are shown.

The final file is recorded from the real running app with Playwright, then muxed with ffmpeg. A recording-only lower-third pill identifies each section; it is not part of the app UI. No screen content is staged or mocked.

| Time | Lower-third caption | What happens in the real app | Narration focus |
|---|---|---|---|
| 0:00–0:10 | DEMO · Shortlist Lens — normal run + edge case | Landing page loads locally with no key. | What Shortlist Lens is; preview of normal + edge run. |
| 0:10–0:21 | NORMAL RUN · 1 — Synthetic resume + pasted JD | Upload `aisha_khan_ai_builder.txt`; paste `jd_ai_solutions_engineer.md`; counter updates; click **Analyse fit**. | Inputs and the runtime JD counter. |
| 0:21–0:35 | NORMAL RUN · 2 — Runtime score and visible formula | Result dashboard appears: **93.8**, Strong fit, 9 matched, 1 gap, live weighted formula. | Runtime score and exact arithmetic, not hardcoded. |
| 0:35–0:50 | NORMAL RUN · 3 — Open the scoring ledger and check the receipts | Open **How this score is calculated**; view earned/available weights; scroll to matched receipts and the Docker gap. | Required vs Preferred weights; experience-backed vs mention-only; explicit gap. |
| 0:50–1:04 | NORMAL RUN · 4 — Three tailored screening questions | Scroll to three numbered questions with gap/claim tags, targets and rationales. | One Docker gap; two verbatim Aisha project/achievement claims. |
| 1:04–1:18 | NORMAL RUN · 5 — Copy and download the five-line summary | Scroll to export card; click **Copy summary** (status confirmation); click **Download .txt** (download confirmation). | Literal five lines; clipboard and file paths. |
| 1:18–1:33 | EDGE CASE · Image-only scanned PDF → honest message, no fake score | Choose `scanned_resume.pdf`; click Analyse. Old result vanishes; plain inline message explains little/no extractable text and no OCR. | Refusal to invent a score; no stale dashboard or exports. |
| 1:33–1:46 | RECOVERY · Valid two-page text-layer PDF works in the same session | Choose `rohan_verma_fde.pdf`; click Analyse. **75.0**, Moderate fit, 7 matched, 3 gaps. | Same-session recovery on a real two-page text PDF. |
| 1:46–2:00 | WRAP-UP · Evidence aid, not a hiring decision | Recovered result remains in view through the closing narration. | Local/no-key, transparent, deterministic; README pointer. |

## Reproduce locally

Requirements for regeneration only: Windows with the Zira SAPI voice, Python dev dependencies, Playwright Chromium and ffmpeg/ffprobe on PATH.

```powershell
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python scripts\record_demo.py
```

`record_demo.py` starts its own Uvicorn process on a free loopback port, removes common LLM API-key variables from that process, generates the narration WAV/transcript/SRT, records Chromium, and muxes the MP4. Working files go to the git-ignored `build/demo-work/`. `scripts/build_demo.ps1` is a thin wrapper.

The `narration.md` and `narration.srt` beside the video are generated from the measured WAV durations and contain the exact spoken text. The final duration, codec and audio checks are recorded in the verification summary.
