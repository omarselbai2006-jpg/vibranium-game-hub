from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse

from app.config import get_settings
from app.qa.runner import runner
from app.qa.summary import REPORTS, brief, build_summary, load_runs
from app.qa.tasks import TASKS
from app.routers.admin import audit
from app.schemas import In
from app.security import AdminUser, AdminWriter, WriteDb

router = APIRouter(prefix="/api/qa", tags=["QA Testing Center"])

LOOPBACK = {"127.0.0.1", "::1"}


class RunIn(In):
    task: str


def local_development_only(request: Request) -> None:
    host = request.client.host if request.client else ""
    if not get_settings().qa_runner_enabled or host not in LOOPBACK:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Тесттер тек жергілікті әзірлеу режимінде іске қосылады"
        )


LocalOnly = Annotated[None, Depends(local_development_only)]


@router.get("/summary")
def summary() -> dict[str, Any]:
    """Жиынтық нәтижелер. «Жобаны қорғау» бетіне де керек, құпия дерек жоқ."""
    return build_summary()


@router.get("/tasks")
def tasks(_: AdminUser) -> dict[str, Any]:
    return {
        "enabled": get_settings().qa_runner_enabled,
        "tasks": [
            {"id": key, "title": t.title, "description": t.description, "estimate": t.estimate}
            for key, t in TASKS.items()
        ],
    }


@router.get("/runs")
def runs(_: AdminUser) -> list[dict[str, Any]]:
    return [brief(r) for r in load_runs()[:50]]


@router.get("/state")
def state(_: AdminUser) -> dict[str, Any]:
    return runner.state()


@router.post("/runs", status_code=status.HTTP_202_ACCEPTED)
def start(data: RunIn, admin: AdminWriter, db: WriteDb, _: LocalOnly) -> dict[str, Any]:
    if data.task not in TASKS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Мұндай тест тапсырмасы жоқ")
    if not runner.start(data.task):
        raise HTTPException(status.HTTP_409_CONFLICT, "Басқа тест орындалып жатыр")
    audit(db, admin, "qa.run", TASKS[data.task].title)
    db.commit()
    return runner.state()


@router.post("/cancel")
def cancel(_admin: AdminUser, _: LocalOnly) -> dict[str, Any]:
    if not runner.cancel():
        raise HTTPException(status.HTTP_409_CONFLICT, "Орындалып жатқан тест жоқ")
    return runner.state()


@router.get("/report/{kind}")
def report(kind: Literal["pdf", "docx"], _: AdminUser) -> FileResponse:
    """Есеп әр жүктеген сайын соңғы нақты нәтижелерден қайта жасалады."""
    from app.qa.report import build_reports  # matplotlib баяу жүктеледі, тек қажет кезде

    try:
        build_reports()
    except PermissionError:
        raise HTTPException(
            409, "Есеп файлы басқа бағдарламада ашық тұр. Оны жауып, қайта жүктеңіз"
        ) from None
    return FileResponse(REPORTS / f"report.{kind}", filename=f"VIBRANIUM_GAME_HUB_esep.{kind}")
