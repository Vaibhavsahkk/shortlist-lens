# Shortlist Lens demo — narration transcript

Voice: Microsoft Zira Desktop (Windows SAPI). All fixtures are synthetic.

## 01 — Intro · 000.00s–009.82s

Hi, this is Shortlist Lens: an evidence-first resume matcher that runs locally, with no API key. Watch a normal run, then a messy PDF edge case and recovery.

## 02 — Normal run: inputs · 010.14s–020.93s

First, I upload Aisha's synthetic resume as plain text and paste the fictional AI Solutions Engineer job description. The counter confirms what the server will receive. Now I'll analyse the fit.

## 03 — Normal run: score · 021.25s–034.51s

There's the runtime score: ninety-three point eight out of one hundred, a strong fit. Nine job-description skills are evidenced, with one gap. The formula on screen shows the exact weighted arithmetic behind that number, not a hardcoded result.

## 04 — Normal run: ledger + receipts · 034.83s–049.94s

Opening the scoring ledger shows why: required skills weigh one point, preferred half a point, and Aisha earns seven point five out of eight available. Below, every matched skill carries the resume line behind it, labelled experience-backed or mention-only. Docker is explicitly missing.

## 05 — Normal run: questions · 050.26s–064.04s

Next, exactly three screening questions. One targets the Docker gap. The other two quote Aisha's own claims about a practical AI workflow and evaluation checklists. Each card shows its target and rationale, so nothing is generic filler.

## 06 — Normal run: export · 064.36s–077.82s

For the recruiter hand-off, the summary is exactly five lines. Copy puts it on the clipboard, and download saves the same text as a file. It's concise enough for email or a screening note, with matched skills, gaps and screening focus up top.

## 07 — Edge case: scanned PDF · 078.14s–093.24s

Now the edge case. I upload an image-only scanned PDF with no text layer, and re-run. Shortlist Lens refuses to guess. A plain message explains there is little or no extractable text, OCR is unavailable, and the old dashboard and exports disappear.

## 08 — Recovery: genuine PDF · 093.56s–105.44s

The app stays usable. I choose a genuine two-page text-layer PDF instead and analyse again. This candidate scores seventy-five, with seven skills matched and three gaps. Recovery works in the same session.

## 09 — Wrap-up · 105.76s–119.23s

Shortlist Lens is transparent, deterministic and needs no key or external service. It is an evidence aid, not a hiring decision. The README covers the scoring, tests, synthetic data and what I'd build next. Thanks for watching.
