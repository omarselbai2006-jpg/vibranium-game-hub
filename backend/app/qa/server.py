"""Тестке арналған оқшау сервер: бөлек порт, бөлек уақытша база, негізгі деректерге тимейді."""

import contextlib
import os
import secrets
import socket
import subprocess  # nosec B404
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import psutil

from app.config import ROOT

BACKEND = ROOT / "backend"
LOAD_PASSWORD = f"Load{secrets.token_hex(8)}7"


def isolated_env(workdir: Path) -> dict[str, str]:
    return os.environ | {
        "VGH_ENV": "test",
        "VGH_SECRET_KEY": secrets.token_urlsafe(48),
        "VGH_DATABASE_URL": f"sqlite:///{(workdir / 'isolated.db').as_posix()}",
        "VGH_DEMO_ADMIN_PASSWORD": LOAD_PASSWORD,
        "VGH_DEMO_USER_PASSWORD": LOAD_PASSWORD,
        "PYTHONIOENCODING": "utf-8",
    }


def process_tree(pid: int) -> list[psutil.Process]:
    """Windows venv-те python.exe нағыз интерпретаторды еншілес процесс етіп ашады."""
    try:
        root = psutil.Process(pid)
        return [root, *root.children(recursive=True)]
    except psutil.NoSuchProcess:
        return []


def kill_tree(pid: int) -> None:
    for process in reversed(process_tree(pid)):
        with contextlib.suppress(psutil.NoSuchProcess):
            process.kill()


def _wait_until_ready(process: "subprocess.Popen[bytes]", url: str) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("Тест сервері іске қосылмады")
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=1):  # nosec B310
                return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.2)
    raise RuntimeError("Тест сервері 30 секундта жауап бермеді")


def _require_free_port(port: int) -> None:
    """Порттағы бөтен серверді өлшеп қоймау үшін."""
    with socket.socket() as probe:
        probe.settimeout(0.5)
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError(f"{port} порты бос емес: басқа тест жүріп жатыр")


@contextlib.contextmanager
def isolated_server(workdir: Path, port: int, load_users: int = 0) -> Iterator[tuple[str, int]]:
    """(url, pid) қайтарады. Блоктан шыққанда сервер процесі толық тоқтатылады."""
    _require_free_port(port)
    env = isolated_env(workdir)
    seed = [sys.executable, "-m", "app.seed", "--load-users", str(load_users)]
    subprocess.run(  # nosec B603
        seed, cwd=BACKEND, env=env, check=True, stdout=subprocess.DEVNULL
    )
    command = [
        sys.executable, "-m", "uvicorn", "app.main:app",
        "--host", "127.0.0.1", "--port", str(port), "--no-access-log", "--log-level", "warning",
    ]  # fmt: skip
    process = subprocess.Popen(command, cwd=BACKEND, env=env)  # nosec B603
    url = f"http://127.0.0.1:{port}"
    try:
        _wait_until_ready(process, url)
        yield url, process.pid
    finally:
        kill_tree(process.pid)
        process.wait(timeout=10)
