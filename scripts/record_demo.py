"""Record the ~2-minute Shortlist Lens demo from the real running app.

Windows-only helper for reproducing the committed demo:
  python scripts/record_demo.py

It synthesizes narration with the built-in Windows SAPI voice, records a
Chromium session with Playwright (normal run, scanned-PDF edge case and valid
recovery), then muxes H.264/AAC MP4 with ffmpeg. Only synthetic fixtures are
used. The script never edits application code or fixtures.
"""
from __future__ import annotations

import base64
import json
import math
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import wave

from playwright.sync_api import Download, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "demo"
WORK_DIR = ROOT / "build" / "demo-work"
DATA = ROOT / "test_data"
VOICE = "Microsoft Zira Desktop"
RATE = 2
VIEWPORT = {"width": 1440, "height": 900}
GAP = 0.32


SEGMENTS = [
    (
        "01 — Intro",
        "DEMO · Shortlist Lens — normal run + edge case",
        "Hi, this is Shortlist Lens: an evidence-first resume matcher that runs locally, with no API key. Watch a normal run, then a messy PDF edge case and recovery.",
    ),
    (
        "02 — Normal run: inputs",
        "NORMAL RUN · 1 — Synthetic resume + pasted JD",
        "First, I upload Aisha's synthetic resume as plain text and paste the fictional AI Solutions Engineer job description. The counter confirms what the server will receive. Now I'll analyse the fit.",
    ),
    (
        "03 — Normal run: score",
        "NORMAL RUN · 2 — Runtime score and visible formula",
        "There's the runtime score: ninety-three point eight out of one hundred, a strong fit. Nine job-description skills are evidenced, with one gap. The formula on screen shows the exact weighted arithmetic behind that number, not a hardcoded result.",
    ),
    (
        "04 — Normal run: ledger + receipts",
        "NORMAL RUN · 3 — Open the scoring ledger and check the receipts",
        "Opening the scoring ledger shows why: required skills weigh one point, preferred half a point, and Aisha earns seven point five out of eight available. Below, every matched skill carries the resume line behind it, labelled experience-backed or mention-only. Docker is explicitly missing.",
    ),
    (
        "05 — Normal run: questions",
        "NORMAL RUN · 4 — Three tailored screening questions",
        "Next, exactly three screening questions. One targets the Docker gap. The other two quote Aisha's own claims about a practical AI workflow and evaluation checklists. Each card shows its target and rationale, so nothing is generic filler.",
    ),
    (
        "06 — Normal run: export",
        "NORMAL RUN · 5 — Copy and download the literal five-line summary",
        "For the recruiter hand-off, the summary is exactly five lines. Copy puts it on the clipboard, and download saves the same text as a file. It's concise enough for email or a screening note, with matched skills, gaps and screening focus up top.",
    ),
    (
        "07 — Edge case: scanned PDF",
        "EDGE CASE · Image-only scanned PDF → honest message, no fake score",
        "Now the edge case. I upload an image-only scanned PDF with no text layer, and re-run. Shortlist Lens refuses to guess. A plain message explains there is little or no extractable text, OCR is unavailable, and the old dashboard and exports disappear.",
    ),
    (
        "08 — Recovery: genuine PDF",
        "RECOVERY · Valid two-page text-layer PDF works in the same session",
        "The app stays usable. I choose a genuine two-page text-layer PDF instead and analyse again. This candidate scores seventy-five, with seven skills matched and three gaps. Recovery works in the same session.",
    ),
    (
        "09 — Wrap-up",
        "WRAP-UP · Evidence aid, not a hiring decision",
        "Shortlist Lens is transparent, deterministic and needs no key or external service. It is an evidence aid, not a hiring decision. The README covers the scoring, tests, synthetic data and what I'd build next. Thanks for watching.",
    ),
]


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def synthesize(text: str, destination: Path) -> float:
    """Write one SAPI narration segment and return its duration in seconds."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    txt = destination.with_suffix(".txt")
    txt.write_text(text, encoding="utf-8-sig")
    path_ps = str(destination).replace("'", "''")
    text_ps = str(txt).replace("'", "''")
    command = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.SelectVoice('{VOICE}'); $s.Rate = {RATE}; $s.Volume = 100; "
        f"$s.SetOutputToWaveFile('{path_ps}'); "
        f"$s.Speak([System.IO.File]::ReadAllText('{text_ps}')); $s.Dispose();"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=90,
    )
    with wave.open(str(destination), "rb") as wav:
        return wav.getnframes() / wav.getframerate()


def build_narration() -> tuple[list[float], float, list[float]]:
    """Synthesize all segments, then join them with short pauses into one WAV."""
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    (WORK_DIR / "audio").mkdir(exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    durations: list[float] = []
    wav_paths: list[Path] = []
    for index, (label, _caption, text) in enumerate(SEGMENTS, start=1):
        wav_path = WORK_DIR / "audio" / f"{index:02d}.wav"
        duration = synthesize(text, wav_path)
        durations.append(duration)
        wav_paths.append(wav_path)
        print(f"  narration {index:02d}: {duration:6.2f}s  {label}", flush=True)

    combined = WORK_DIR / "narration.wav"
    params = None
    with wave.open(str(wav_paths[0]), "rb") as first:
        params = first.getparams()
    assert params is not None
    frame_rate = params.framerate
    silence_bytes = b"\x00" * (int(frame_rate * GAP) * params.nchannels * params.sampwidth)
    with wave.open(str(combined), "wb") as out:
        out.setparams(params)
        for index, wav_path in enumerate(wav_paths):
            with wave.open(str(wav_path), "rb") as source:
                out.writeframes(source.readframes(source.getnframes()))
            if index < len(wav_paths) - 1:
                out.writeframes(silence_bytes)
    total = sum(durations) + GAP * (len(durations) - 1)

    starts: list[float] = []
    cursor = 0.0
    lines = ["# Shortlist Lens demo — narration transcript", "", "Voice: Microsoft Zira Desktop (Windows SAPI). All fixtures are synthetic.", ""]
    srt: list[str] = []
    for index, ((label, _caption, text), duration) in enumerate(zip(SEGMENTS, durations), start=1):
        starts.append(cursor)
        lines.append(f"## {label} · {cursor:06.2f}s–{cursor + duration:06.2f}s")
        lines.append("")
        lines.append(text)
        lines.append("")
        srt.append(str(index))
        srt.append(f"{srt_time(cursor)} --> {srt_time(cursor + duration)}")
        srt.append(text)
        srt.append("")
        cursor += duration + GAP
    (OUT_DIR / "narration.md").write_text("\n".join(lines), encoding="utf-8")
    (OUT_DIR / "narration.srt").write_text("\n".join(srt), encoding="utf-8")
    print(f"  combined narration: {total:.2f}s; planned video hold: {total + 0.7:.2f}s", flush=True)
    return starts, total, durations


def srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def add_caption_overlay(page) -> None:
    """Add a recording-only lower-third; all content is plain textContent."""
    page.evaluate(
        """() => {
          const box = document.createElement('div');
          box.id = 'demo-caption';
          box.textContent = 'DEMO · Shortlist Lens';
          Object.assign(box.style, {
            position: 'fixed', left: '28px', bottom: '24px', zIndex: '2147483000',
            maxWidth: 'calc(100vw - 56px)', padding: '10px 18px 10px 34px',
            background: '#123f3a', color: '#fffaf1', borderRadius: '999px',
            font: '600 14px/1.4 "Segoe UI", Arial, sans-serif',
            letterSpacing: '0.015em', boxShadow: '0 10px 28px rgba(10, 37, 34, 0.28)',
            border: '1px solid rgba(255, 250, 241, 0.22)'
          });
          const dot = document.createElement('span');
          Object.assign(dot.style, {
            position: 'absolute', left: '14px', top: '50%', width: '9px', height: '9px',
            marginTop: '-4.5px', borderRadius: '50%', background: '#f2a18a'
          });
          box.appendChild(dot);
          document.body.appendChild(box);
        }"""
    )


def set_caption(page, text: str) -> None:
    page.evaluate(
        """(text) => {
          const box = document.getElementById('demo-caption');
          if (!box) return;
          [...box.childNodes].forEach((node) => { if (node.nodeType === Node.TEXT_NODE) node.remove(); });
          box.appendChild(document.createTextNode(text));
        }""",
        text,
    )


class Pacer:
    def __init__(self, t0: float) -> None:
        self.t0 = t0

    def now(self) -> float:
        return time.perf_counter() - self.t0

    def wait_until(self, seconds: float) -> None:
        remaining = seconds - self.now()
        if remaining > 0:
            time.sleep(remaining)

    def during(self, start: float, duration: float, fraction: float) -> None:
        self.wait_until(start + duration * fraction)


def record(starts: list[float], total: float, durations: list[float]) -> Path:
    port = free_port()
    url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(("OPENAI_", "ANTHROPIC_", "GEMINI_", "GROQ_", "AZURE_OPENAI")) or key in {"HF_TOKEN", "API_KEY"}:
            env.pop(key, None)
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    ready = False
    deadline = time.time() + 20
    while time.time() < deadline:
        if server.poll() is not None:
            break
        try:
            with urllib.request.urlopen(url + "/api/health", timeout=1) as response:
                if response.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(0.15)
    if not ready:
        server.terminate()
        raise RuntimeError("Demo server did not start")

    raw_dir = WORK_DIR / "raw"
    if raw_dir.exists():
        shutil.rmtree(raw_dir)
    raw_dir.mkdir(parents=True)
    jd = (DATA / "jds" / "jd_ai_solutions_engineer.md").read_text(encoding="utf-8")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport=VIEWPORT,
                record_video_dir=str(raw_dir),
                record_video_size=VIEWPORT,
                accept_downloads=True,
                permissions=["clipboard-read", "clipboard-write"],
            )
            page = context.new_page()
            page.set_default_timeout(12000)
            t0 = time.perf_counter()
            pacer = Pacer(t0)
            page.goto(url, wait_until="networkidle")
            context.grant_permissions(["clipboard-read", "clipboard-write"], origin=url)
            add_caption_overlay(page)
            browser_errors: list[str] = []
            page.on("pageerror", lambda exc: browser_errors.append(str(exc)))
            def mark(label: str) -> None:
                print(f"    [{pacer.now():6.1f}s] {label}", flush=True)

            # 01 — landing overview, then drift down toward the analyser.
            set_caption(page, SEGMENTS[0][1])
            pacer.wait_until(starts[0] + 0.55)

            # 02 — upload synthetic TXT resume and paste the synthetic JD.
            start = starts[1]
            pacer.wait_until(start - 0.2)
            set_caption(page, SEGMENTS[1][1])
            page.locator("#analyzer").scroll_into_view_if_needed()
            page.set_input_files("#resume-input", str(DATA / "resumes" / "aisha_khan_ai_builder.txt"))
            page.locator("#jd-input").focus()
            page.fill("#jd-input", jd)
            mark("inputs filled")
            pacer.during(start, durations[1], 0.62)
            # Click slightly after most of the narration has described the inputs.
            click_at = starts[2] - 2.6
            pacer.wait_until(max(pacer.now(), click_at))
            page.click("#analyze-btn")
            page.wait_for_selector("#results:not([hidden])", timeout=12000)
            page.wait_for_selector("#loading-state", state="hidden", timeout=12000)
            mark("normal results visible")

            # 03 — score and visible formula.
            start = starts[2]
            pacer.wait_until(start)
            set_caption(page, SEGMENTS[2][1])
            mark("score segment start")
            pacer.during(start, durations[2], 0.55)

            # 04 — open ledger, then move down to receipts/chips.
            start = starts[3]
            pacer.wait_until(start)
            set_caption(page, SEGMENTS[3][1])
            page.locator("#ledger-toggle").scroll_into_view_if_needed()
            pacer.during(start, durations[3], 0.06)
            page.click("#ledger-toggle")
            mark("ledger opened")
            pacer.during(start, durations[3], 0.40)
            page.locator(".evidence-grid").scroll_into_view_if_needed()
            mark("evidence receipts in view")
            pacer.during(start, durations[3], 0.92)

            # 05 — three question cards.
            start = starts[4]
            pacer.wait_until(start)
            set_caption(page, SEGMENTS[4][1])
            page.locator(".questions-card").scroll_into_view_if_needed()
            mark("questions in view")
            pacer.during(start, durations[4], 0.93)

            # 06 — copy then download the exact five-line summary.
            start = starts[5]
            pacer.wait_until(start)
            set_caption(page, SEGMENTS[5][1])
            page.locator(".export-card").scroll_into_view_if_needed()
            pacer.during(start, durations[5], 0.24)
            page.click("#copy-summary")
            page.wait_for_selector("#export-status:has-text('Copied')")
            mark("copy confirmed")
            pacer.during(start, durations[5], 0.55)
            with page.expect_download():
                page.click("#download-summary")
            page.wait_for_selector("#export-status:has-text('Downloaded')")
            mark("download confirmed")
            pacer.during(start, durations[5], 0.93)

            # 07 — scanned/image-only PDF edge case.
            start = starts[6]
            pacer.wait_until(start - 0.2)
            set_caption(page, SEGMENTS[6][1])
            page.locator("#dropzone").scroll_into_view_if_needed()
            pacer.during(start, durations[6], 0.16)
            page.set_input_files("#resume-input", str(DATA / "edge" / "scanned_resume.pdf"))
            pacer.during(start, durations[6], 0.47)
            page.click("#analyze-btn")
            page.wait_for_selector("#resume-error:not([hidden])")
            page.wait_for_selector("#loading-state", state="hidden")
            mark("scanned error visible")
            pacer.during(start, durations[6], 0.93)

            # 08 — recovery with a genuine two-page text-layer PDF.
            start = starts[7]
            pacer.wait_until(start)
            set_caption(page, SEGMENTS[7][1])
            page.set_input_files("#resume-input", str(DATA / "resumes" / "rohan_verma_fde.pdf"))
            pacer.during(start, durations[7], 0.22)
            page.click("#analyze-btn")
            page.wait_for_selector("#results:not([hidden])", timeout=12000)
            page.wait_for_selector("#loading-state", state="hidden")
            page.locator("#results").evaluate("el => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 14)")
            mark("recovery score visible")
            pacer.during(start, durations[7], 0.93)

            # 09 — closing.
            start = starts[8]
            pacer.wait_until(start)
            set_caption(page, SEGMENTS[8][1])
            pacer.wait_until(total + 0.75)
            mark("recording hold complete")
            if browser_errors:
                raise RuntimeError("Browser page errors during demo: " + "; ".join(browser_errors))
            video = page.video
            context.close()
            browser.close()
            raw_video = Path(video.path())
            delivered = raw_dir / "shortlist-lens-demo.webm"
            shutil.copyfile(raw_video, delivered)
            return delivered
    finally:
        server.terminate()
        try:
            server.wait(timeout=8)
        except subprocess.TimeoutExpired:
            server.kill()


def probe(path: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration,size,format_name:stream=index,codec_type,codec_name,width,height,pix_fmt,sample_rate,channels", "-of", "json", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def mux(raw_video: Path, narration_wav: Path) -> Path:
    output = OUT_DIR / "shortlist-lens-demo.mp4"
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH")
    command = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(raw_video), "-i", str(narration_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "1",
        "-movflags", "+faststart",
        "-metadata", "title=Shortlist Lens — 2-minute demo",
        "-metadata", "comment=Normal run plus scanned-PDF edge case and valid recovery; synthetic data only.",
        str(output),
    ]
    subprocess.run(command, check=True, timeout=240)
    # Keep a small preview poster next to the video for easy recognition.
    poster = OUT_DIR / "demo-poster.jpg"
    subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(output), "-ss", "00:00:03", "-frames:v", "1", "-q:v", "3", str(poster)], check=True, timeout=60)
    return output


def main() -> None:
    print("Synthesizing narration with Windows SAPI...", flush=True)
    starts, total, durations = build_narration()
    if "--audio-only" in sys.argv:
        print("Audio-only run complete:", WORK_DIR / "narration.wav")
        return
    print(f"Recording Chromium at {VIEWPORT['width']}x{VIEWPORT['height']} for ~{total + 1:.1f}s...", flush=True)
    raw_video = record(starts, total, durations)
    raw_info = probe(raw_video)
    print("  raw video duration:", raw_info["format"]["duration"], "seconds", flush=True)
    print("Muxing H.264/AAC with ffmpeg...", flush=True)
    output = mux(raw_video, WORK_DIR / "narration.wav")
    info = probe(output)
    duration = float(info["format"]["duration"])
    streams = {stream["codec_type"]: stream for stream in info["streams"]}
    print(f"  final: {output}", flush=True)
    print(f"  duration: {duration:.2f}s  size: {int(info['format']['size'])/1048576:.2f} MiB", flush=True)
    print(f"  video: {streams['video']['codec_name']} {streams['video']['width']}x{streams['video']['height']} {streams['video'].get('pix_fmt')}", flush=True)
    print(f"  audio: {streams['audio']['codec_name']} {streams['audio'].get('sample_rate')} Hz channels={streams['audio'].get('channels')}", flush=True)
    if not 110 <= duration <= 135:
        print("WARNING: duration outside the ~2-minute target; review narration pacing.", flush=True)


if __name__ == "__main__":
    main()
