"""
run.py - Launcher for Claude Tool-Use Demo.
Double-click START_BACKEND.bat which calls this file.
"""
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser

# Always work from this file's directory
BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)

UVICORN  = os.path.join(BASE, ".venv", "Scripts", "uvicorn.exe")
DOTENV   = os.path.join(BASE, ".env")
PORT     = 8000
URL      = f"http://localhost:{PORT}"

print("=" * 50)
print("  Claude Tool-Use Demo")
print(f"  Starting at {URL}")
print("=" * 50)
print()

# ── Check venv exists ────────────────────────
if not os.path.exists(UVICORN):
    print("ERROR: .venv not found!")
    print("Run this first:")
    print("  python -m venv .venv")
    print("  .venv\\Scripts\\pip install -r requirements.txt")
    input("\nPress Enter to exit...")
    sys.exit(1)

# ── Load API key from .env into environment ──
if os.path.exists(DOTENV):
    with open(DOTENV) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ[k.strip()] = v.strip()

if not os.environ.get("ANTHROPIC_API_KEY"):
    print("WARNING: ANTHROPIC_API_KEY not found in .env")

# ── Kill anything already on the port ────────
try:
    result = subprocess.run(
        ["netstat", "-ano"],
        capture_output=True, text=True
    )
    for line in result.stdout.splitlines():
        if f":{PORT} " in line and "LISTENING" in line:
            pid = line.strip().split()[-1]
            subprocess.run(["taskkill", "/F", "/PID", pid],
                           capture_output=True)
            print(f"Stopped old process on port {PORT} (PID {pid})")
    time.sleep(1)
except Exception:
    pass

# ── Start uvicorn ────────────────────────────
print("[1/3] Starting server...")
proc = subprocess.Popen(
    [UVICORN, "backend.main:app",
     "--host", "0.0.0.0",
     "--port", str(PORT)],
    cwd=BASE,
    env=os.environ.copy(),
)

# ── Wait until server responds ───────────────
print("[2/3] Waiting for server to be ready", end="", flush=True)
ready = False
for _ in range(20):
    time.sleep(1)
    print(".", end="", flush=True)
    try:
        urllib.request.urlopen(f"{URL}/api/health", timeout=2)
        ready = True
        break
    except Exception:
        pass

print()

if not ready:
    print("\nERROR: Server did not start in time.")
    proc.terminate()
    input("Press Enter to exit...")
    sys.exit(1)

# ── Open browser ─────────────────────────────
print("[3/3] Opening browser...")
webbrowser.open(URL)

print()
print("=" * 50)
print(f"  App is running at {URL}")
print("  CLOSE THIS WINDOW to stop the server.")
print("=" * 50)

# ── Keep alive ───────────────────────────────
try:
    proc.wait()
except KeyboardInterrupt:
    proc.terminate()
