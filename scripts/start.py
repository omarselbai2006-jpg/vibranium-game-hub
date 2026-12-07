"""Backend пен Frontend серверлерін бір терезеде іске қосады. Тоқтату: Ctrl+C немесе stop.bat."""

import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVERS = {
    8000: (
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        "backend",
    ),
    5173: (
        [
            "node",
            "node_modules/vite/bin/vite.js",
            "--host",
            "127.0.0.1",
            "--port",
            "5173",
            "--strictPort",
        ],
        "frontend",
    ),
}


def listening(port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(0.3)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def main() -> int:
    busy = [port for port in SERVERS if listening(port)]
    if busy:
        print(f"Порт бос емес: {', '.join(map(str, busy))}. Алдымен stop.bat іске қосыңыз.")
        return 1
    subprocess.run([sys.executable, "-m", "app.seed"], cwd=ROOT / "backend", check=True)
    processes: list[subprocess.Popen[bytes]] = []
    try:
        for command, folder in SERVERS.values():
            processes.append(subprocess.Popen(command, cwd=ROOT / folder))
        opened = False
        while all(process.poll() is None for process in processes):
            if not opened and all(map(listening, SERVERS)):
                opened = True
                print(
                    "\nСайт дайын: http://127.0.0.1:5173\nТоқтату: Ctrl+C немесе stop.bat\n",
                    flush=True,
                )
                if "--no-browser" not in sys.argv:
                    webbrowser.open("http://127.0.0.1:5173")
            time.sleep(0.5)
        print("Серверлер тоқтады.")
        return 0 if opened else 1
    except KeyboardInterrupt:
        return 0
    finally:
        for process in processes:
            process.terminate()


if __name__ == "__main__":
    sys.exit(main())
