"""One-command local launcher. Use Python 3.11 or 3.12."""
import os
from pathlib import Path
import subprocess
import sys
import venv

root = Path(__file__).resolve().parent
env = root / ".venv"
python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
requirements = root / "requirements.txt"
marker = env / "installed-requirements.txt"


def main():
    if sys.version_info < (3, 10):
        sys.exit("Install Python 3.11 or 3.12 and run this file again.")
    if not python.is_file():
        print("Creating an isolated Python environment in the project folder...", flush=True)
        venv.create(env, with_pip=True)
    if not marker.exists() or marker.read_bytes() != requirements.read_bytes():
        print("Installing dashboard packages. Internet access is needed for setup.", flush=True)
        subprocess.run([python, "-m", "pip", "install", "-r", requirements], check=True, cwd=root)
        marker.write_bytes(requirements.read_bytes())
    print("Starting SS-DSS at http://127.0.0.1:8501 — press Ctrl+C to stop.", flush=True)
    subprocess.run([python, "-m", "streamlit", "run", "app.py", "--server.address=127.0.0.1",
                    "--server.port=8501", "--browser.serverAddress=127.0.0.1"], cwd=root, check=True,
                   env={**os.environ, "SSDSS_LOCAL_SQLITE": "1"})


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except subprocess.CalledProcessError:
        sys.exit("Setup or launch failed. Check the message above and see README.md.")
