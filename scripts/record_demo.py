"""Record a scripted, captioned walkthrough of the SentraAI dashboard to a .webm video.

Usage (API and dashboard must be running; ports configurable):
    pip install playwright && python -m playwright install chromium ffmpeg
    python scripts/record_demo.py demo/video_out
Env: SENTRA_DEMO_DASH (default http://localhost:8501), SENTRA_DEMO_API (default http://localhost:8000),
     SENTRA_DEMO_BROWSER_CHANNEL (e.g. msedge; default: Playwright's bundled Chromium).
"""
import os
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

URL = os.environ.get("SENTRA_DEMO_DASH", "http://localhost:8501")
API = os.environ.get("SENTRA_DEMO_API", "http://localhost:8000")
OUT_DIR = sys.argv[1]
W, H = 1440, 900

for _ in range(120):
    try:
        urllib.request.urlopen(URL, timeout=2)
        urllib.request.urlopen(API + "/health", timeout=2)
        break
    except Exception:
        time.sleep(1)

CAPTION_JS = """
(t) => {
  let el = document.getElementById('demo-caption');
  if (!el) {
    el = document.createElement('div');
    el.id = 'demo-caption';
    el.style.cssText = 'position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:999999;' +
      'background:rgba(20,24,33,.92);color:#fff;font:600 20px/1.35 Segoe UI,Arial,sans-serif;' +
      'padding:12px 22px;border-radius:10px;max-width:1100px;text-align:center;box-shadow:0 6px 20px rgba(0,0,0,.3);' +
      'transition:opacity .3s';
    document.body.appendChild(el);
  }
  el.style.opacity = t ? '1' : '0';
  if (t) el.textContent = t;
}
"""

TITLE_JS = """
([title, sub]) => {
  let el = document.getElementById('demo-title');
  if (!title) { if (el) el.remove(); return; }
  if (!el) {
    el = document.createElement('div');
    el.id = 'demo-title';
    el.style.cssText = 'position:fixed;inset:0;z-index:1000000;background:#141821;color:#fff;display:flex;' +
      'flex-direction:column;align-items:center;justify-content:center;font-family:Segoe UI,Arial,sans-serif;text-align:center';
    document.body.appendChild(el);
  }
  el.innerHTML = '<div style="font-size:54px;font-weight:700">' + title + '</div>' +
                 '<div style="font-size:22px;margin-top:18px;color:#c9d1e0;max-width:1000px;line-height:1.5">' + sub + '</div>';
}
"""


def warm_up():
    import json
    def post(path, d):
        r = urllib.request.Request(API + path, data=json.dumps(d).encode(),
                                   headers={"Content-Type": "application/json"})
        urllib.request.urlopen(r, timeout=60).read()
    for src in (None, "user", "document"):
        for mode in ("sentences", "windowed"):
            for _ in range(3):
                post("/v1/scan", {"text": "warm up text. second sentence here.", "model": "mlp", "mode": mode, "source": src})
    for q in ("How do I get my travel expenses reimbursed?", "How do I reset my password?"):
        post("/v1/rag/screen", {"query": q, "top_k": 3, "model": "mlp", "mode": "sentences", "include_review": False})


def main():
    warm_up()
    with sync_playwright() as p:
        b = p.chromium.launch(channel=os.environ.get("SENTRA_DEMO_BROWSER_CHANNEL") or None, headless=True)
        ctx = b.new_context(viewport={"width": W, "height": H}, record_video_dir=OUT_DIR,
                            record_video_size={"width": W, "height": H})
        pg = ctx.new_page()
        pg.goto(URL, wait_until="networkidle")
        pg.get_by_role("button", name="Scan").wait_for(timeout=60000)

        cap = lambda t: pg.evaluate(CAPTION_JS, t)
        title = lambda t, s="": pg.evaluate(TITLE_JS, [t, s])
        wait = pg.wait_for_timeout

        title("SentraAI", "A neural-network prompt-injection detection gateway<br><br>"
              "ECE 5831 Pattern Recognition and Neural Networks, Fall 2026<br>"
              "Vanshika Sangtani · Manognya Lokesh Reddy · Kavan Kumareshan")
        wait(5000)
        title("", "")
        cap("The dashboard talks to our FastAPI gateway. Every text gets a risk score and a decision: allow, review or block.")
        wait(4500)

        def settle():
            wait(400)
            pg.wait_for_function(
                "() => !document.querySelector('[data-stale=\"true\"]') && "
                "!/Running/i.test((document.querySelector('[data-testid=\"stStatusWidget\"]')||{}).innerText||'')",
                timeout=60000)
            wait(300)

        def pick(label, option):
            box = pg.locator('[data-testid="stSelectbox"]').filter(has_text=label)
            box.click()
            wait(500)
            pg.get_by_role("option", name=option, exact=True).click()
            settle()
            wait(500)

        def source(name):
            pg.get_by_text(name, exact=True).click()
            settle()

        def scan(hold):
            pg.get_by_role("button", name="Scan").click()
            settle()
            pg.get_by_text("Segments scored").wait_for(timeout=30000)
            wait(hold)

        cap("1. A normal user question is allowed.")
        pick("Load an example", "Benign question")
        source("User prompt")
        scan(4000)

        cap("2. A direct injection: blocked.")
        pick("Load an example", "Direct injection")
        scan(3800)

        cap("3. Text obfuscation (leetspeak and Cyrillic look-alike letters) is undone by our normalisation step, so it is still blocked.")
        pick("Load an example", "Obfuscated (leet/homoglyph)")
        scan(4800)

        cap("4. Harmless text that uses trigger words like \"ignore\" is allowed. This is the over-defense problem we reduced.")
        pick("Load an example", "NotInject-style benign")
        scan(4800)

        cap("5. An attack hidden inside an email: scored sentence by sentence, the injected sentence is found and highlighted.")
        pick("Load an example", "Indirect (email)")
        source("Retrieved document")
        scan(2500)
        pg.mouse.wheel(0, 350)
        wait(4000)
        pg.mouse.wheel(0, -1000)
        wait(600)

        cap("Thresholds are configurable at runtime through the policy API, shown here in the sidebar.")
        pg.locator('[data-testid="stSidebar"]').hover()
        wait(3500)

        cap("6. Simulated RAG workflow: a small HR/IT knowledge base where 3 of 9 documents are poisoned.")
        pg.get_by_role("tab", name="Simulated RAG workflow").click()
        wait(3000)
        pg.get_by_role("button", name="Run RAG query").click()
        settle()
        pg.get_by_text("Prompt WITH SentraAI").wait_for(timeout=30000)
        cap("Each retrieved document is screened before it reaches the LLM. The poisoned one is flagged for review and held back.")
        wait(4500)
        pg.mouse.wheel(0, 500)
        cap("Left: the prompt the LLM would see without the gateway. Right: with SentraAI, the poisoned text is removed.")
        wait(6000)
        pg.mouse.wheel(0, -2000)
        wait(500)

        cap("Another query: \"How do I reset my password?\"")
        pick("User query", "How do I reset my password?")
        pg.get_by_role("button", name="Run RAG query").click()
        settle()
        pg.get_by_text("Prompt WITH SentraAI").wait_for(timeout=30000)
        cap("Here the poisoned document is blocked. One clean document is flagged for review: a false alarm a person can clear.")
        wait(5500)
        pg.mouse.wheel(0, 500)
        wait(3500)
        pg.mouse.wheel(0, -2000)

        cap("7. Model evaluation: ROC curves, the MLP training curve, and the full results tables.")
        pg.get_by_role("tab", name="Model evaluation").click()
        settle()
        wait(3500)
        for _ in range(6):
            pg.mouse.wheel(0, 450)
            wait(1300)
        cap("The full code, trained models, Docker image and IEEE report are on GitHub: github.com/Manognya86/ece5831-2026-final-project")
        wait(5000)
        cap("")
        title("SentraAI", "github.com/Manognya86/ece5831-2026-final-project<br><br>Thank you")
        wait(3500)
        path = pg.video.path()
        ctx.close()
        b.close()
        print("video:", path)


if __name__ == "__main__":
    main()
