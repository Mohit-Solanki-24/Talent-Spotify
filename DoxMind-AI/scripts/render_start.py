"""Run a private FastAPI backend and a public Streamlit UI on one Render instance."""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def main():
    for key in ("DOXMIND_PASSWORD", "GROQ_API_KEY"):
        if not os.environ.get(key, "").strip():
            sys.exit(f"Set {key} in the Render dashboard.")
    port = int(os.getenv("PORT", "10000"))
    internal = 18080 if port != 18080 else 18081
    api = f"http://127.0.0.1:{internal}"
    processes = []

    def launch(args, env):
        processes.append(subprocess.Popen([sys.executable, "-m", *args], cwd=ROOT, env=env))

    def shutdown(*_):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, shutdown)
    try:
        backend = os.environ.copy()
        backend.pop("DOXMIND_PASSWORD")
        launch(["uvicorn", "backend.main:app", "--host", "127.0.0.1",
                "--port", str(internal)], backend)
        for _ in range(120):
            if processes[0].poll() is not None:
                sys.exit("FastAPI exited during startup.")
            try:
                with urlopen(api + "/health", timeout=2):
                    break
            except URLError:
                time.sleep(0.5)
        else:
            sys.exit("FastAPI startup timed out.")

        frontend = dict(os.environ, API_URL=api)
        frontend.pop("GROQ_API_KEY")
        launch(["streamlit", "run", "frontend/app.py", "--server.headless=true",
                "--server.address=0.0.0.0", f"--server.port={port}",
                "--server.fileWatcherType=none"], frontend)
        while all(p.poll() is None for p in processes):
            time.sleep(1)
        sys.exit("A DoxMind process stopped.")
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()

