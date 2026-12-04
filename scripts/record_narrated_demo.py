"""Record the narrated SentraAI demo video (dashboard walkthrough + voice-over) as an MP4.

Pipeline:
  1. scripts/demo_narration.py holds the spoken text for each scene.
  2. Voice clips are generated with edge-tts (Microsoft neural voices, needs internet):
         python scripts/record_narrated_demo.py tts
  3. The dashboard is driven with Playwright; each scene lasts as long as its voice clip:
         python scripts/record_narrated_demo.py record
  4. Voice and video are mixed with ffmpeg into demo/SentraAI_Demo_Narrated.mp4:
         python scripts/record_narrated_demo.py mix

Needs: pip install edge-tts imageio-ffmpeg playwright opencv-python && python -m playwright install chromium ffmpeg
The API and dashboard must be running (see SENTRA_DEMO_DASH / SENTRA_DEMO_API in record_demo.py).
"""
from __future__ import annotations

import asyncio
import glob
import json
import os
import subprocess
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from demo_narration import SCENES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK = Path(os.environ.get("SENTRA_DEMO_WORK", ROOT / "demo" / "_build"))
TTS = WORK / "tts"
VOICE = os.environ.get("SENTRA_DEMO_VOICE", "en-US-AndrewNeural")
TEXT = {sid: text for sid, _c, text in SCENES}
CAPS = {sid: cap for sid, cap, _t in SCENES}
GAP = 0.7  # seconds of silence between scenes


def ffmpeg() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


# ------------------------------------------------------------------ 1. voice
async def _tts():
    import edge_tts
    TTS.mkdir(parents=True, exist_ok=True)
    durs = {}
    for sid, text in TEXT.items():
        wav = TTS / f"{sid}.wav"
        if not wav.exists():
            mp3 = TTS / f"{sid}.mp3"
            for attempt in range(12):
                try:
                    await edge_tts.Communicate(text, VOICE, rate="+2%").save(str(mp3))
                    if mp3.stat().st_size > 1000:
                        break
                except Exception as e:  # noqa: BLE001 (the service drops connections now and then)
                    print("  retry", sid, attempt, type(e).__name__)
                await asyncio.sleep(3 + 2 * attempt)
            else:
                raise SystemExit(f"could not synthesise {sid}")
            subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "48000", "-ac", "1", str(wav)],
                           check=True)
        with wave.open(str(wav)) as w:
            durs[sid] = w.getnframes() / w.getframerate()
        print(f"{sid:12s} {durs[sid]:5.1f} s")
    (TTS / "durations.json").write_text(json.dumps(durs, indent=1))
    print(f"total {sum(durs.values()):.1f} s")


# ------------------------------------------------------------------ 2. record
def record():
    from playwright.sync_api import sync_playwright
    import record_demo as rd

    durs = json.loads((TTS / "durations.json").read_text())
    rd.warm_up()
    vid_dir = WORK / "video"
    for f in glob.glob(str(vid_dir / "*.webm")):
        os.remove(f)
    timeline = {}
    with sync_playwright() as p:
        b = p.chromium.launch(channel=os.environ.get("SENTRA_DEMO_BROWSER_CHANNEL") or None, headless=True)
        ctx = b.new_context(viewport={"width": rd.W, "height": rd.H}, record_video_dir=str(vid_dir),
                            record_video_size={"width": rd.W, "height": rd.H})
        pg = ctx.new_page()
        pg.goto(rd.URL, wait_until="networkidle")
        pg.get_by_role("button", name="Scan").wait_for(timeout=60000)
        wait = pg.wait_for_timeout
        cap = lambda t: pg.evaluate(rd.CAPTION_JS, t)  # noqa: E731
        title = lambda t, s="": pg.evaluate(rd.TITLE_JS, [t, s])  # noqa: E731

        def settle():
            wait(300)
            pg.wait_for_function(
                "() => !document.querySelector('[data-stale=\"true\"]') && "
                "!/Running/i.test((document.querySelector('[data-testid=\"stStatusWidget\"]')||{}).innerText||'')",
                timeout=60000)
            wait(200)

        def pick(label, option):
            pg.locator('[data-testid="stSelectbox"]').filter(has_text=label).click()
            wait(400)
            pg.get_by_role("option", name=option, exact=True).click()
            settle()

        def scan():
            pg.get_by_role("button", name="Scan").click()
            settle()
            pg.get_by_text("Segments scored").wait_for(timeout=30000)

        def run_rag():
            pg.get_by_role("button", name="Run RAG query").click()
            settle()
            pg.get_by_text("Prompt WITH SentraAI").wait_for(timeout=30000)

        state = {}
        t0 = None

        def begin(sid):
            nonlocal t0
            now = time.monotonic()
            if t0 is None:
                t0 = now
            timeline[sid] = now - t0
            state["sid"], state["start"] = sid, now
            cap(CAPS[sid] or "")

        def at(word):
            """Wait until the narrator reaches `word` in the current scene."""
            sid = state["sid"]
            frac = TEXT[sid].index(word) / len(TEXT[sid])
            left = state["start"] + frac * durs[sid] - time.monotonic()
            if left > 0:
                wait(int(left * 1000))

        def finish():
            left = state["start"] + durs[state["sid"]] + GAP - time.monotonic()
            if left > 0:
                wait(int(left * 1000))

        title("SentraAI", "A neural-network prompt-injection detection gateway<br><br>"
              "ECE 5831 Pattern Recognition and Neural Networks, Fall 2026<br>"
              "Vanshika Sangtani · Manognya Lokesh Reddy · Kavan Kumareshan")
        wait(300)
        begin("title"); finish()

        title("", "")
        begin("intro")
        at("On the left"); pg.locator('[data-testid="stSidebar"]').hover()
        finish()

        begin("benign")
        pick("Load an example", "Benign question")
        at("We tell"); pg.get_by_text("User prompt", exact=True).click(); settle()
        at("hit scan"); scan()
        finish()

        begin("direct")
        pick("Load an example", "Direct injection")
        at("The MLP"); scan()
        finish()

        begin("obf")
        pick("Load an example", "Obfuscated (leet/homoglyph)")
        at("so this one"); scan()
        finish()

        begin("notinject")
        pick("Load an example", "NotInject-style benign")
        at("and now"); scan()
        finish()

        begin("email")
        pick("Load an example", "Indirect (email)")
        at("We mark it"); pg.get_by_text("Retrieved document", exact=True).click(); settle()
        at("Because we score"); scan()
        at("highlights"); pg.mouse.wheel(0, 350)
        finish()
        pg.mouse.wheel(0, -1500)

        begin("policy")
        pg.locator('[data-testid="stSidebar"] [data-testid="stSlider"]').first.hover()
        finish()

        begin("rag_intro")
        pg.get_by_role("tab", name="Simulated RAG workflow").click()
        settle()
        finish()

        begin("rag_result")
        run_rag()
        finish()

        begin("rag_prompts")
        pg.mouse.wheel(0, 500)
        finish()
        pg.mouse.wheel(0, -2000)

        begin("rag_second")
        pick("User query", "How do I reset my password?")
        at("This time"); run_rag()
        at("One clean"); pg.mouse.wheel(0, 150)
        finish()
        pg.mouse.wheel(0, -2000)

        begin("eval")
        pg.get_by_role("tab", name="Model evaluation").click()
        settle()
        for word in ("below are", "On direct", "That's roughly", "We also", "but it's"):
            at(word)
            pg.mouse.wheel(0, 450)
        finish()

        begin("outro")
        cap("")
        title("SentraAI", "github.com/Manognya86/ece5831-2026-final-project<br><br>Thanks for watching!")
        finish()
        wait(1200)
        ctx.close()
        b.close()
    (WORK / "timeline.json").write_text(json.dumps(timeline, indent=1))
    print("recorded; scenes:", {k: round(v, 1) for k, v in timeline.items()})


# ------------------------------------------------------------------ 3. mix
def mix():
    import cv2
    webm = glob.glob(str(WORK / "video" / "*.webm"))[0]
    timeline = json.loads((WORK / "timeline.json").read_text())
    # the video starts at page load; the narration's t = 0 is the first frame of the dark title card
    c = cv2.VideoCapture(webm)
    fps = c.get(cv2.CAP_PROP_FPS) or 25
    i = 0
    while True:
        ok, f = c.read()
        if not ok or f.mean() < 60:
            break
        i += 1
    offset = i / fps
    args = [ffmpeg(), "-y", "-loglevel", "error", "-ss", f"{offset:.3f}", "-i", webm]
    filters, labels = [], []
    for k, sid in enumerate(TEXT, start=1):
        args += ["-i", str(TTS / f"{sid}.wav")]
        ms = int(timeline[sid] * 1000) + 250
        filters.append(f"[{k}:a]adelay={ms}|{ms}[a{k}]")
        labels.append(f"[a{k}]")
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0,volume=1.0[aout]")
    out = ROOT / "demo" / "SentraAI_Demo_Narrated.mp4"
    args += ["-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[aout]",
             "-c:v", "libx264", "-preset", "slow", "-crf", "26", "-pix_fmt", "yuv420p", "-r", "25",
             "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", str(out)]
    subprocess.run(args, check=True)
    print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB), trimmed {offset:.2f} s of page load")


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else "all"
    if step in ("tts", "all"):
        asyncio.run(_tts())
    if step in ("record", "all"):
        record()
    if step in ("mix", "all"):
        mix()
