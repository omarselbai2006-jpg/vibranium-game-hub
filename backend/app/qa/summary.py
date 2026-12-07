"""Сақталған іске қосулардан QA Testing Center көрсеткіштерін жинайды."""

import json
import re
import subprocess  # nosec B404
import time
from shutil import which
from typing import Any

from app.config import ROOT
from app.qa import runner
from app.qa.tasks import CATEGORIES, MAX_ERROR_PERCENT, MAX_P95_MS, STAGES, TASKS

Data = dict[str, Any]
WORKFLOW = ROOT / ".github" / "workflows" / "test.yml"
REPORTS = ROOT / "reports"


def load_runs() -> list[Data]:
    """Жаңасы бірінші."""
    files = sorted(runner.RUNS_DIR.glob("*.json"), reverse=True)
    return [json.loads(f.read_text("utf-8")) for f in files]


def brief(run: Data) -> Data:
    cases = run.get("cases", [])
    return {
        "id": run["id"],
        "task": run["task"],
        "title": run["title"],
        "status": run["status"],
        "started_at": run["started_at"],
        "seconds": run["seconds"],
        "error": run.get("error"),
        "total": len(cases),
        "passed": sum(c["outcome"] == "passed" for c in cases),
        "failed": sum(c["outcome"] == "failed" for c in cases),
        "load": [
            {k: s[k] for k in ("users", "p95_ms", "rps", "error_percent", "passed")}
            for s in run.get("load", [])
        ],
    }


def _command(*argv: str) -> str:
    executable = which(argv[0])
    if not executable:
        return ""
    try:
        done = subprocess.run(  # nosec B603
            [executable, *argv[1:]],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=8,
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


_ci_cache: tuple[float, Data] | None = None


def ci_status() -> Data:
    """GitHub қосылмаса, ешқандай build күйі көрсетілмейді."""
    global _ci_cache
    if _ci_cache and time.monotonic() - _ci_cache[0] < 60:
        return _ci_cache[1]
    remote = _command("git", "remote", "get-url", "origin") if (ROOT / ".git").exists() else ""
    match = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?$", remote)
    status: Data = {
        "workflow": WORKFLOW.exists(),
        "connected": bool(match),
        "repository": match.group(1) if match else None,
        "last_run": None,
    }
    if match:
        output = _command(
            "gh", "run", "list", "--repo", match.group(1), "--workflow", "test.yml",
            "--limit", "1", "--json", "status,conclusion,url,createdAt,headBranch",
        )  # fmt: skip
        status["last_run"] = next(iter(json.loads(output or "[]")), None)
    _ci_cache = (time.monotonic(), status)
    return status


def _criteria(summary: Data) -> list[Data]:
    """Дәлелдің күйі. Балл қоймайды: бағаны оқытушы өзі шешеді."""
    categories = {c["id"]: c for c in summary["tests"]["categories"]}

    def tests_state(*ids: str) -> tuple[str, str]:
        found = [categories[i] for i in ids]
        total, passed = sum(c["total"] for c in found), sum(c["passed"] for c in found)
        if not total:
            return "missing", "Тест әлі іске қосылмаған"
        return ("done" if passed == total else "failed"), f"{passed}/{total} тест өтті"

    load = summary["load"]
    load_ok = sum(s["passed"] for s in load)
    if not load:
        load_state = ("missing", "Locust әлі іске қосылмаған")
    else:
        worst = max(load, key=lambda s: s["users"])
        state = (
            "failed" if load_ok < len(load) else "done" if len(load) == len(STAGES) else "partial"
        )
        load_state = (
            state,
            f"{load_ok}/{len(STAGES)} кезең шектен аспады, {worst['users']} пайдаланушыда "
            f"P95 {worst['p95_ms']:.0f} мс",
        )

    security_state, security_text = tests_state("security")
    bandit = summary["bandit"]
    if bandit:
        security_text += f", Bandit: {bandit['high'] + bandit['medium'] + bandit['low']} ескерту"
        if bandit["high"]:
            security_state = "failed"

    auto_state, auto_text = tests_state(*CATEGORIES)
    coverage = summary["coverage"]
    if coverage:
        auto_text += f", бизнес-логика қамтуы {coverage['business']}%".replace(".", ",")

    ci = summary["ci"]
    if not ci["workflow"]:
        ci_state = ("missing", "Workflow файлы жоқ")
    elif not ci["connected"]:
        ci_state = ("partial", "Workflow дайын, GitHub қосылмаған")
    elif ci["last_run"] and ci["last_run"]["conclusion"] == "success":
        ci_state = ("done", "GitHub Actions соңғы іске қосуы сәтті")
    elif ci["last_run"] and ci["last_run"]["conclusion"]:
        ci_state = ("failed", f"GitHub Actions: {ci['last_run']['conclusion']}")
    else:
        ci_state = ("partial", "GitHub қосылған, іске қосу нәтижесі жоқ")

    files = [p for p in ("report.pdf", "report.docx") if (REPORTS / p).exists()]
    report_state = ("done", "PDF және DOCX файлдары дайын") if len(files) == 2 else (
        "missing", "Есеп әлі жасалмаған"
    )  # fmt: skip
    rows = [
        ("Жүйе архитектурасы", 10, ("done", "7 компонент, 14 ықтимал қате сипатталған")),
        ("REST API тестілеу", 15, tests_state("api")),
        ("Деректер қорын тестілеу", 10, tests_state("database")),
        ("Жүктемелік тестілеу", 15, load_state),
        ("Қауіпсіздік тестілеуі", 15, (security_state, security_text)),
        ("Автоматтандырылған тесттер", 15, (auto_state, auto_text)),
        ("CI/CD", 10, ci_state),
        ("Есеп және қорытынды", 10, report_state),
    ]
    return [
        {"number": n, "title": title, "max_points": points, "status": state, "evidence": text}
        for n, (title, points, (state, text)) in enumerate(rows, start=1)
    ]


def _warnings(runs: list[Data]) -> list[str]:
    """Соңғы іске қосу аяқталмай қалса, көрсетілген нәтиженің ескі екені айтылады."""
    broken: dict[str, Data] = {}
    kinds = [lambda t, k=key: k in t.categories for key in CATEGORIES]
    for matches in [*kinds, lambda t: bool(t.stages)]:
        latest = next((r for r in runs if r["task"] in TASKS and matches(TASKS[r["task"]])), None)
        if latest and latest["status"] == "error":
            broken[latest["id"]] = latest
    return [
        f"«{r['title']}» соңғы рет қатемен тоқтады: {r['error']}. Бұрынғы нәтиже көрсетілген."
        for r in broken.values()
    ]


def build_summary() -> Data:
    """Әр санат үшін соңғы аяқталған нәтиже алынады."""
    history = [r for r in load_runs() if r["status"] != "cancelled"]
    runs = [r for r in history if r["status"] != "error"]
    cases: list[Data] = []
    categories = []
    for key, title in CATEGORIES.items():
        source = next(
            (r for r in runs if any(c["category"] == key for c in r.get("cases", ()))), None
        )
        found = [c for c in source["cases"] if c["category"] == key] if source else []
        cases += found
        categories.append(
            {
                "id": key,
                "title": title,
                "total": len(found),
                "passed": sum(c["outcome"] == "passed" for c in found),
                "failed": sum(c["outcome"] == "failed" for c in found),
                "seconds": round(sum(c["seconds"] for c in found), 2),
                "run_at": source["started_at"] if source else None,
            }
        )
    stages = []
    for users in STAGES:
        stage = next((s for r in runs for s in r.get("load", ()) if s["users"] == users), None)
        if stage:
            stages.append(stage)

    total = len(cases)
    passed = sum(c["outcome"] == "passed" for c in cases)
    requests = sum(s["requests"] for s in stages)
    summary: Data = {
        "tests": {
            "total": total,
            "passed": passed,
            "failed": sum(c["outcome"] == "failed" for c in cases),
            "skipped": sum(c["outcome"] == "skipped" for c in cases),
            "pass_rate": round(passed / total * 100, 1) if total else None,
            "categories": categories,
        },
        "cases": cases,
        "coverage": next((r["coverage"] for r in runs if r.get("coverage")), None),
        "bandit": next((r["bandit"] for r in runs if r.get("bandit")), None),
        "load": stages,
        "load_limits": {"p95_ms": MAX_P95_MS, "error_percent": MAX_ERROR_PERCENT},
        "avg_response_ms": round(sum(s["avg_ms"] * s["requests"] for s in stages) / requests, 1)
        if requests
        else None,
        "ci": ci_status(),
        "warnings": _warnings(history),
    }
    summary["criteria"] = _criteria(summary)
    return summary
