"""Start the SentraAI API (port 8000) and dashboard (port 8501) with one command.

Usage:  python run.py            # Ctrl+C stops both
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))


def wait_for(url: str, timeout: float = 60) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2)
            return True
        except Exception:  # noqa: BLE001
            time.sleep(0.5)
    return False


def main() -> int:
    if not os.path.exists(os.path.join(ROOT, "models", "mlp.pt")):
        print("models/mlp.pt not found - run `python -m sentra.train` first.")
        return 1
    api = subprocess.Popen([sys.executable, "-m", "uvicorn", "api.main:app", "--port", "8000"], cwd=ROOT)
    if not wait_for("http://localhost:8000/health"):
        print("API failed to start")
        api.terminate()
        return 1
    dash = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app/dashboard.py",
                             "--server.port", "8501", "--server.headless", "true"], cwd=ROOT)
    print("\n  API:        http://localhost:8000/docs\n  Dashboard:  http://localhost:8501\n  Ctrl+C to stop\n")
    try:
        while api.poll() is None and dash.poll() is None:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for p in (dash, api):
            p.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
