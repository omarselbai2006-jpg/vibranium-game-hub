"""Тест тапсырмаларын нақты орындап, нәтижесін reports/runs/*.json файлына сақтайды."""

import csv
import json
import os
import subprocess  # nosec B404
import sys
import tempfile
import threading
import time
from collections import Counter, deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

import psutil

from app.config import ROOT
from app.qa.server import LOAD_PASSWORD, isolated_server, kill_tree, process_tree
from app.qa.tasks import MAX_ERROR_PERCENT, MAX_P95_MS, STAGES, TASKS, Stage
from app.timeutils import utcnow

RUNS_DIR = ROOT / "reports" / "runs"
LOAD_PORT = 8021
SERVER_CORES = [0, 1]
MAX_SERVER_RAM_MB = 1024

Log = Callable[[str], None]
Result = dict[str, Any]


class Cancelled(Exception):
    pass


def run_command(
    argv: list[str], log: Log, cancel: threading.Event, timeout: int, env: dict[str, str]
) -> int:
    process = subprocess.Popen(  # nosec B603
        argv,
        cwd=ROOT,
        env=os.environ | {"PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"} | env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    def read_output() -> None:
        for line in process.stdout or ():
            log(line.rstrip())

    reader = threading.Thread(target=read_output, daemon=True)
    reader.start()
    deadline = time.monotonic() + timeout
    try:
        while process.poll() is None:
            if cancel.wait(0.2):
                raise Cancelled
            if time.monotonic() > deadline:
                raise TimeoutError(f"Тапсырма {timeout} секундтан асып кетті")
    finally:
        if process.poll() is None:
            kill_tree(process.pid)
            process.wait(timeout=10)
        reader.join(timeout=5)
    return process.returncode


def run_pytest(
    categories: tuple[str, ...], coverage: bool, log: Log, cancel: threading.Event, tmp: Path
) -> Result:
    report = tmp / "tests.json"
    paths = [f"tests/test_{name}.py" for name in categories]
    argv = [sys.executable, "-m", "pytest", "-v", "--tb=short", "-p", "no:cacheprovider", *paths]
    if coverage:
        argv += [
            "--cov",
            f"--cov-report=json:{tmp / 'coverage.json'}",
            "--cov-report=html:reports/coverage",
        ]
    env = {"VGH_TEST_JSON": str(report), "COVERAGE_FILE": str(tmp / ".coverage")}
    code = run_command(argv, log, cancel, 600, env)
    if code not in (0, 1) or not report.exists():
        raise RuntimeError(f"pytest {code} кодымен тоқтады")
    result: Result = {"cases": json.loads(report.read_text("utf-8"))}
    if code == 1 and all(c["outcome"] != "failed" for c in result["cases"]):
        raise RuntimeError("pytest қате тапты, бірақ ол нақты тестке тіркелмеді")
    if coverage:
        result["coverage"] = parse_coverage(json.loads((tmp / "coverage.json").read_text("utf-8")))
    return result


def parse_coverage(data: Result) -> Result:
    files = []
    for name, info in sorted(data["files"].items()):
        summary = info["summary"]
        files.append(
            {
                "file": name.replace("\\", "/").removeprefix("backend/"),
                "statements": summary["num_statements"],
                "covered": summary["covered_lines"],
                "percent": round(summary["percent_covered"], 1),
            }
        )
    # Негізгі бизнес-логика: QA құралдарынан басқа қолданба кодының бәрі.
    business = [f for f in files if not f["file"].startswith("app/qa/")]
    statements = sum(f["statements"] for f in business)
    covered = sum(f["covered"] for f in business)
    return {
        "total": round(data["totals"]["percent_covered"], 1),
        "business": round(covered / statements * 100, 1) if statements else 0,
        "files": [f for f in files if f["statements"]],
    }


def run_bandit(log: Log, cancel: threading.Event, tmp: Path) -> Result:
    report = tmp / "bandit.json"
    argv = [
        sys.executable,
        "-m",
        "bandit",
        "-r",
        "backend/app",
        "-f",
        "json",
        "-o",
        str(report),
        "-q",
    ]
    run_command(argv, log, cancel, 120, {})
    data = json.loads(report.read_text("utf-8"))
    issues = [
        {
            "id": item["test_id"],
            "severity": item["issue_severity"],
            "confidence": item["issue_confidence"],
            "text": item["issue_text"],
            "file": item["filename"].replace("\\", "/"),
            "line": item["line_number"],
        }
        for item in data["results"]
    ]
    severity = Counter(i["severity"].lower() for i in issues)
    log(f"Bandit: {len(issues)} ескерту")
    return {
        "lines": data["metrics"]["_totals"]["loc"],
        "suppressed": data["metrics"]["_totals"]["skipped_tests"],
        "high": severity["high"],
        "medium": severity["medium"],
        "low": severity["low"],
        "issues": issues,
    }


class ResourceSampler:
    """Сервер процесінің CPU және RAM көрсеткіштерін секунд сайын өлшейді."""

    def __init__(self, pid: int, abort: threading.Event) -> None:
        self.samples: list[dict[str, float]] = []
        self.exceeded = False
        self._abort = abort
        self._stop = threading.Event()
        self._processes = process_tree(pid)
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def __enter__(self) -> "ResourceSampler":
        for process in self._processes:
            process.cpu_percent()  # бірінші шақыру өлшеуді бастайды
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def _loop(self) -> None:
        while not self._stop.wait(1):
            try:
                cpu = sum(p.cpu_percent() for p in self._processes) / len(SERVER_CORES)
                ram = sum(p.memory_info().rss for p in self._processes) / 1024**2
            except psutil.NoSuchProcess:
                return
            self.samples.append(
                {"t": round(time.time()), "cpu": round(cpu, 1), "ram": round(ram, 1)}
            )
            if ram > MAX_SERVER_RAM_MB:
                self.exceeded = True
                self._abort.set()


def _number(value: str) -> float:
    return 0.0 if value in ("", "N/A") else float(value)


def parse_locust(prefix: Path, stage: Stage, samples: list[dict[str, float]]) -> Result:
    with open(f"{prefix}_stats.csv", encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    with open(f"{prefix}_stats_history.csv", encoding="utf-8", newline="") as file:
        history = [r for r in csv.DictReader(file) if r["Name"] == "Aggregated"]
    total = next(r for r in rows if r["Name"] == "Aggregated")
    requests, failures = int(total["Request Count"]), int(total["Failure Count"])
    error_percent = round(failures / requests * 100, 2) if requests else 100.0
    p95 = _number(total["95%"])
    rps = _number(total["Requests/s"])
    resources = {s["t"]: s for s in samples}
    start = int(history[0]["Timestamp"])
    series = []
    for row in history:
        stamp = int(row["Timestamp"])
        usage = resources.get(stamp) or resources.get(stamp - 1) or {}
        series.append(
            {
                "t": stamp - start,
                "users": int(row["User Count"]),
                "rps": round(_number(row["Requests/s"]), 1),
                "median": _number(row["50%"]),
                "p95": _number(row["95%"]),
                "cpu": usage.get("cpu"),
                "ram": usage.get("ram"),
            }
        )
    cpu = [s["cpu"] for s in samples] or [0.0]
    ram = [s["ram"] for s in samples] or [0.0]
    return {
        "users": stage.users,
        "seconds": stage.seconds,
        "requests": requests,
        "failures": failures,
        "error_percent": error_percent,
        "avg_ms": round(_number(total["Average Response Time"]), 1),
        "median_ms": _number(total["50%"]),
        "p95_ms": p95,
        "max_ms": round(_number(total["Max Response Time"]), 1),
        "rps": round(rps, 1),
        "throughput_kbs": round(rps * _number(total["Average Content Size"]) / 1024, 1),
        "cpu_avg": round(sum(cpu) / len(cpu), 1),
        "cpu_max": max(cpu),
        "ram_avg": round(sum(ram) / len(ram), 1),
        "ram_max": max(ram),
        "passed": requests > 0 and error_percent <= MAX_ERROR_PERCENT and p95 <= MAX_P95_MS,
        "endpoints": [
            {
                "name": f"{r['Type']} {r['Name']}",
                "requests": int(r["Request Count"]),
                "failures": int(r["Failure Count"]),
                "avg_ms": round(_number(r["Average Response Time"]), 1),
                "p95_ms": _number(r["95%"]),
            }
            for r in rows
            if r["Name"] != "Aggregated"
        ],
        "series": series,
    }


def run_load(stages: tuple[int, ...], log: Log, cancel: threading.Event, tmp: Path) -> list[Result]:
    results = []
    with isolated_server(tmp, LOAD_PORT, load_users=max(stages)) as (url, pid):
        for process in process_tree(pid):
            process.cpu_affinity(SERVER_CORES)
        log(f"Оқшау сервер: {url}, {len(SERVER_CORES)} ядро, RAM шегі {MAX_SERVER_RAM_MB} МБ")
        for key in stages:
            stage = STAGES[key]
            log(f"Кезең: {stage.users} пайдаланушы, {stage.seconds} секунд")
            prefix = tmp / f"stage{stage.users}"
            argv = [
                sys.executable, "-m", "locust", "-f", "load_tests/locustfile.py", "--headless",
                "--host", url, "--users", str(stage.users),
                "--spawn-rate", str(max(1, stage.users // 10)),
                "--run-time", f"{stage.seconds}s", "--csv", str(prefix),
                "--only-summary", "--exit-code-on-error", "0",
            ]  # fmt: skip
            with ResourceSampler(pid, cancel) as sampler:
                try:
                    code = run_command(
                        argv, log, cancel, stage.seconds + 60, {"VGH_LOAD_PASSWORD": LOAD_PASSWORD}
                    )
                except Cancelled:
                    if sampler.exceeded:
                        raise RuntimeError("Сервер RAM шегінен асты, тест тоқтатылды") from None
                    raise
            if code != 0:
                raise RuntimeError(f"Locust {code} кодымен тоқтады")
            results.append(parse_locust(prefix, stage, sampler.samples))
    return results


def execute(task_id: str, log: Log, cancel: threading.Event) -> Result:
    """Тапсырманы орындап, нәтижені сақтайды. Қате болса да жазба қалады."""
    task = TASKS[task_id]
    started = utcnow()
    run: Result = {
        "id": f"{started:%Y%m%d-%H%M%S}-{task_id}",
        "task": task_id,
        "title": task.title,
        "status": "passed",
        "started_at": started.isoformat(),
    }
    try:
        with tempfile.TemporaryDirectory(prefix="vgh-qa-", ignore_cleanup_errors=True) as folder:
            tmp = Path(folder)
            if task.categories:
                run |= run_pytest(task.categories, task.coverage, log, cancel, tmp)
            if task.bandit:
                run["bandit"] = run_bandit(log, cancel, tmp)
            if task.stages:
                run["load"] = run_load(task.stages, log, cancel, tmp)
        if (
            any(c["outcome"] == "failed" for c in run.get("cases", ()))
            or run.get("bandit", {}).get("high")
            or not all(s["passed"] for s in run.get("load", ()))
        ):
            run["status"] = "failed"
    except Cancelled:
        run["status"] = "cancelled"
    except Exception as error:  # нәтиже тарихында қатенің себебі көрінуі керек
        run["status"] = "error"
        run["error"] = str(error)
        log(f"Қате: {error}")
    finished = utcnow()
    run["finished_at"] = finished.isoformat()
    run["seconds"] = round((finished - started).total_seconds(), 1)
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    path = RUNS_DIR / f"{run['id']}.json"
    draft = path.with_suffix(".tmp")
    draft.write_text(json.dumps(run, ensure_ascii=False, indent=1), "utf-8")
    draft.replace(path)
    return run


class Runner:
    """Бір уақытта тек бір тапсырма орындалады."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cancel = threading.Event()
        self._thread: threading.Thread | None = None
        self._log: deque[str] = deque(maxlen=300)
        self.task: str | None = None
        self.started_at: str | None = None
        self.last: Result | None = None

    @property
    def busy(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, task_id: str) -> bool:
        with self._lock:
            if self.busy:
                return False
            self._cancel = threading.Event()
            self._log.clear()
            self.task, self.started_at, self.last = task_id, utcnow().isoformat(), None
            self._thread = threading.Thread(target=self._run, args=(task_id,), daemon=True)
            self._thread.start()
            return True

    def _run(self, task_id: str) -> None:
        self.last = execute(task_id, self._log.append, self._cancel)

    def cancel(self) -> bool:
        if not self.busy:
            return False
        self._cancel.set()
        return True

    def state(self) -> Result:
        return {
            "busy": self.busy,
            "task": self.task,
            "started_at": self.started_at,
            "log": list(self._log),
            "last_id": self.last["id"] if self.last else None,
            "last_status": self.last["status"] if self.last else None,
        }


runner = Runner()
