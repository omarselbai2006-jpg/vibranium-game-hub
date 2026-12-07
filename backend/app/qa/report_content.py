"""Есептің мәтіні. Сандардың бәрі summary ішіндегі нақты нәтижелерден алынады."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import ROOT
from app.timeutils import club_tz, utcnow

Data = dict[str, Any]
# Блок: ("h1" | "h2" | "p", мәтін), ("ul", [жолдар]), ("img", файл, атауы),
#       ("table", атауы, тақырыптар, жолдар, баған үлестері)
Block = tuple[Any, ...]

SECTIONS = [
    "Жұмыстың мақсаты",
    "Жобаның сипаттамасы",
    "Ақпараттық жүйенің архитектурасы",
    "Қолданылған технологиялар",
    "REST API интеграциялық тестілеу",
    "Деректер қорын тестілеу",
    "Жүктемелік тестілеу",
    "Қауіпсіздік тестілеуі",
    "Автоматтандырылған тесттер",
    "CI/CD",
    "Анықталған қателер",
    "Қателерді түзету жолдары",
    "Кестелер мен графиктер",
    "Қорытынды",
    "Бақылау сұрақтарына жауаптар",
]

TECHNOLOGIES = [
    ("React, TypeScript, Vite", "Интерфейс және типтерді компиляция кезінде тексеру"),
    ("Tailwind CSS, shadcn/ui, Framer Motion", "Дизайн жүйесі, қолжетімді компоненттер, анимация"),
    ("Recharts", "Интерактивті диаграммалар"),
    ("Python, FastAPI, Pydantic", "REST API және деректерді тексеру"),
    ("SQLAlchemy, SQLite, Alembic", "Деректер қоры, транзакциялар, миграциялар"),
    ("PyJWT, Argon2id", "Сессия токендері және құпиясөзді хештеу"),
    ("pytest, pytest-cov, Playwright", "Автоматтандырылған тесттер және код қамтуы"),
    ("Locust, psutil", "Жүктеме және сервер ресурстарын өлшеу"),
    ("Bandit, ruff, mypy, ESLint", "Статикалық талдау"),
    ("GitHub Actions", "CI/CD"),
]

QUESTIONS = [
    (
        "Интеграциялық тестілеу деген не және ол unit тесттен несімен ерекшеленеді?",
        "Unit тест бір функцияны бөлек тексереді, мысалы, баға формуласын. Интеграциялық тест бірнеше бөліктің бірге жұмысын тексереді: бұл жобада HTTP сұраныс маршруттан, авторизациядан, бизнес-ережеден өтіп, SQLite базасына жетеді.",
    ),
    (
        "REST API тестілеуде қандай HTTP кодтары тексеріледі?",
        "200 сәтті оқу немесе өзгерту, 201 жасалды, 204 жойылды, 400 бұзылған JSON немесе рұқсат етілмеген уақыт, 401 авторизация жоқ, 403 құқық жетпейді, 404 табылмады, 409 қайшылық (орын бос емес), 422 өріс мәні қате, 429 тым көп әрекет.",
    ),
    (
        "Транзакция мен rollback не үшін керек?",
        "Транзакция бірнеше өзгерісті бір бүтін етеді: не бәрі сақталады, не ештеңе сақталмайды. Қате шықса, rollback базаны бастапқы күйіне қайтарады.",
    ),
    (
        "Қосарлы броннан жүйе қалай қорғалған?",
        "Екі деңгей бар. Жазу сұраныстары BEGIN IMMEDIATE арқылы кезекпен орындалады, сондықтан екінші сұраныс біріншінің нәтижесін көреді. Код қатесі болған жағдайда SQL триггер қиылысқан жазбаны қабылдамайды.",
    ),
    (
        "Жүктемелік тестілеуде P95 көрсеткіші нені білдіреді?",
        "Сұраныстардың 95 пайызы осы уақыттан тез орындалғанын көрсетеді. Орташа мән баяу сұраныстарды жасырып қалуы мүмкін, ал P95 пайдаланушылардың көпшілігі сезетін ең нашар жағдайды көрсетеді.",
    ),
    (
        "Аутентификация мен авторизацияның айырмашылығы неде?",
        "Аутентификация пайдаланушының кім екенін анықтайды (email, құпиясөз, JWT). Авторизация оған не істеуге болатынын шешеді (ойыншы немесе әкімші).",
    ),
    (
        "Құпиясөзді неге хештеп сақтау керек?",
        "База ұрланса да, хештен бастапқы құпиясөзді шығару өте қиын. Argon2id әр құпиясөзге кездейсоқ тұз қосады және есептеуді әдейі баяулатады.",
    ),
    (
        "CI/CD не береді?",
        "Әр push кезінде код таза ортада орнатылып, тексеріледі. Қате негізгі тармаққа түспей тұрып көрінеді және тексеру адамның есіне байланысты болмайды.",
    ),
]


def _num(value: float, digits: int = 0) -> str:
    return f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")


def _when(value: str | None) -> str:
    return f"{datetime.fromisoformat(value).astimezone(club_tz()):%d.%m.%Y %H:%M}" if value else "–"


def _cases_table(title: str, cases: list[Data]) -> Block:
    rows = [
        [
            c["title"],
            f"{_num(c['seconds'] * 1000)} мс",
            {"passed": "PASS", "failed": "FAIL"}.get(c["outcome"], "SKIP"),
        ]
        for c in cases
    ]
    return ("table", title, ["Тест", "Уақыты", "Нәтиже"], rows, [74, 13, 13])


def load_conclusion(stages: list[Data], limits: Data) -> str:
    if not stages:
        return "Жүктемелік тест әлі іске қосылмаған, сондықтан қорытынды жасалмайды."
    first, last = stages[0], stages[-1]
    failed = [str(s["users"]) for s in stages if not s["passed"]]
    border = f"P95 {limits['p95_ms']} мс және қате үлесі {_num(limits['error_percent'])}%"
    verdict = (
        f"Қабылданған шектен ({border}) мына кезеңдер асты: {', '.join(failed)} пайдаланушы."
        if failed
        else f"Өлшенген кезеңдердің ешқайсысы қабылданған шектен ({border}) аспады."
    )
    return (
        f"{verdict} {first['users']} пайдаланушыда P95 {_num(first['p95_ms'])} мс, {last['users']} пайдаланушыда "
        f"{_num(last['p95_ms'])} мс болды. Секундтағы сұраныс саны {_num(first['rps'], 1)} мәнінен {_num(last['rps'], 1)} "
        f"мәніне жетті, сервердің орташа CPU жүктемесі {_num(first['cpu_avg'], 1)}% мәнінен {_num(last['cpu_avg'], 1)}% "
        f"мәніне өзгерді, RAM ең көбі {_num(max(s['ram_max'] for s in stages))} МБ болды."
    )


def build_blocks(summary: Data, charts: dict[str, Path]) -> list[Block]:
    architecture = json.loads((ROOT / "docs" / "architecture.json").read_text("utf-8"))
    findings = json.loads((ROOT / "docs" / "findings.json").read_text("utf-8"))
    tests, coverage, bandit, stages = (summary[k] for k in ("tests", "coverage", "bandit", "load"))
    titles = iter(f"{n}. {title}" for n, title in enumerate(SECTIONS, start=1))
    blocks: list[Block] = []

    def h1() -> None:
        blocks.append(("h1", next(titles)))

    def p(text: str) -> None:
        blocks.append(("p", text))

    def cases(category: str) -> list[Data]:
        return [c for c in summary["cases"] if c["category"] == category]

    def image(path: Path | None, title: str) -> None:
        if path and path.exists():
            blocks.append(("img", path, title))

    def shot(name: str, title: str) -> None:
        image(ROOT / "screenshots" / f"{name}.png", title)

    h1()
    p(
        "Жұмыстың мақсаты: нақты жұмыс істейтін ақпараттық жүйе құрып, оның архитектурасын талдау және REST API, деректер қоры, өнімділік пен қауіпсіздік бойынша кешенді тестілеу жүргізу, тексеруді автоматтандыру."
    )
    blocks.append(("ul", [
        "жүйенің компоненттері мен олардың байланысын сипаттау, ықтимал қателерді анықтау;",
        "REST API мен SQLite базасына интеграциялық тесттер жазу;",
        "Locust арқылы 5, 20, 50 және 100 виртуалды пайдаланушымен жүктеме беру;",
        "қорғаныс тексерулерін және Bandit талдауын орындау;",
        "тесттерді pytest, Playwright және GitHub Actions арқылы автоматтандыру.",
    ]))  # fmt: skip

    h1()
    p(
        "VIBRANIUM GAME HUB компьютерлік клубты басқаруға және ойын орындарын онлайн брондауға арналған веб-жүйе. Клуб ойдан шығарылған, төлем демонстрациялық, нақты банк операциялары жоқ."
    )
    p(
        "Клубта 30 компьютер және үш аймақ бар: STANDARD ZONE (12 орын, 500 ₸/сағ), PRO ZONE (12 орын, 800 ₸/сағ), VIBRANIUM VIP (6 орын, 1 500 ₸/сағ). Бұл бастапқы тарифтер, әкімші оларды өзгерте алады."
    )
    blocks.append(("ul", [
        "ойыншы картадан орын таңдайды, күнін, уақытын және ұзақтығын белгілейді, құнын бірден көреді;",
        "жеке кабинетте белсенді брондар, тарих, ойналған сағат және шығын көрсетіледі;",
        "әкімші компьютерлерді, пайдаланушыларды, брондарды және тарифтерді басқарады, статистика мен журналды көреді;",
        "QA Testing Center тесттерді іске қосып, нақты нәтижелерін сақтайды.",
    ]))  # fmt: skip
    shot("01-home", "Басты бет")
    shot("03-booking-form", "Орын картасы және брондау формасы")
    shot("08-admin-computers", "Әкімші панелі, компьютерлерді басқару")

    h1()
    p(
        "Жүйе клиент-серверлік архитектураға құрылған. Браузердегі React қолданбасы REST API арқылы FastAPI серверіне сұраныс жібереді, сервер рөл мен деректерді тексеріп, SQLite базасымен транзакция арқылы жұмыс істейді."
    )
    image(charts.get("architecture"), "Жүйе компоненттері және деректер ағыны")
    names = {c["id"]: c["title"] for c in architecture["components"]}
    blocks.append(("table", "Деректер ағыны", ["Қайдан", "Қайда", "Не беріледі"],
        [[names[x["from"]], names[x["to"]], x["label"]] for x in architecture["links"]], [25, 25, 50]))  # fmt: skip
    for component in architecture["components"]:
        blocks.append(("h2", f"{component['title']} ({component['tech']})"))
        p(component["role"])
        blocks.append(("table", f"{component['title']}: ықтимал қателер", ["Ықтимал қате", "Анықтау", "Алдын алу"],
            [[e["title"], e["detect"], e["prevent"]] for e in component["errors"]], [34, 33, 33]))  # fmt: skip

    h1()
    blocks.append(
        (
            "table",
            "Технологиялар",
            ["Технология", "Міндеті"],
            [list(t) for t in TECHNOLOGIES],
            [45, 55],
        )
    )

    h1()
    api_cases = cases("api")
    http = [(c["title"], h) for c in api_cases for h in c["http"]]
    api_ok = {c["title"]: c["outcome"] == "passed" for c in api_cases}
    p(
        f"Тесттер FastAPI қолданбасына нақты HTTP сұраныстар жібереді, әр тест таза уақытша базадан басталады. Барлығы {len(api_cases)} тест, {len(http)} сұраныс орындалды. GET, POST, PUT, DELETE әдістері, бос дене, бұзылған JSON, жоқ идентификатор және авторизация тексерілді."
    )
    codes = sorted({h["actual"] for _, h in http})
    if codes:
        p(f"Осы санатта алынған HTTP кодтары: {', '.join(map(str, codes))}.")
    blocks.append(("table", "REST API тесттерінің нәтижесі",
        ["Тест", "Method", "Endpoint", "Күтілген", "Нақты", "мс", "Нәтиже"],
        [[t, h["method"], h["endpoint"], h["expected"], h["actual"], _num(h["ms"], 1), "PASS" if api_ok[t] else "FAIL"] for t, h in http],
        [30, 10, 27, 9, 8, 7, 9]))  # fmt: skip

    h1()
    p(
        "Тест базасы Alembic миграцияларымен уақытша бумада жасалады, негізгі дерекқор файлына тимейді. Қосылым, CRUD, транзакция, rollback, бірегейлік, сыртқы кілттер, CHECK шектеулері және қосарлы бронға қарсы триггер тексерілді."
    )
    blocks.append(_cases_table("Деректер қоры тесттерінің нәтижесі", cases("database")))

    h1()
    p(
        "Locust 127.0.0.1 адресіндегі бөлек серверге қосылады: уақытша база, бөлек порт, екі процессор ядросы, 1024 МБ RAM шегі. Шектен асса, тест өзі тоқтайды. Виртуалды пайдаланушы картаны ашады, ойын іздейді, орын брондап, одан бас тартады, әрекеттер арасында 0,5–1,5 секунд күтеді."
    )
    if stages:
        blocks.append(("table", "Жүктеме кезеңдерін салыстыру",
            ["Пайд.", "Мин", "Сұраныс", "Орташа, мс", "P95, мс", "RPS", "КБ/с", "Қате, %", "CPU, %", "RAM, МБ", "Нәтиже"],
            [[s["users"], _num(s["seconds"] / 60), _num(s["requests"]), _num(s["avg_ms"], 1), _num(s["p95_ms"]), _num(s["rps"], 1), _num(s["throughput_kbs"]), _num(s["error_percent"], 2), _num(s["cpu_avg"], 1), _num(s["ram_max"]), "PASS" if s["passed"] else "FAIL"] for s in stages],
            [8, 6, 11, 11, 9, 9, 9, 9, 9, 9, 10]))  # fmt: skip
        p("CPU бөлінген екі ядроға шаққандағы орташа мән, RAM ең жоғары мән.")
    p(load_conclusion(stages, summary["load_limits"]))
    if stages:
        slow = max(stages[-1]["endpoints"], key=lambda e: e["p95_ms"])
        p(
            f"Ең баяу сұраныс {slow['name']}: {stages[-1]['users']} пайдаланушы кезеңінде оның P95 мәні {_num(slow['p95_ms'])} мс. Бұл бүкіл сұраныс бойынша P95 мәнінен бөлек қаралады, өйткені әр виртуалды пайдаланушы бір рет қана кіреді."
        )

    h1()
    p(
        "Тек өз қолданбамыздың қорғанысы тексерілді: валидация, құпиясөз талабы, қате кіру деректері, қорғалған маршруттар, рөлдер, хештеу, логтар, қателерді қауіпсіз өңдеу."
    )
    blocks.append(_cases_table("Қауіпсіздік тесттерінің нәтижесі", cases("security")))
    if bandit:
        p(
            f"Bandit {_num(bandit['lines'])} жол Python кодын талдады. Нәтиже: High {bandit['high']}, Medium {bandit['medium']}, Low {bandit['low']}. {bandit['suppressed']} жер қолмен қаралып, nosec белгісімен ақталды: олар бекітілген аргументтермен ашылатын процестер мен демо деректер генераторы."
        )

    h1()
    for warning in summary["warnings"]:
        p(f"Назар аударыңыз. {warning}")
    p(
        f"Барлығы {tests['total']} автоматты тест бар: {tests['passed']} сәтті, {tests['failed']} сәтсіз, {tests['skipped']} өткізілген."
    )
    blocks.append(("table", "Тест санаттары", ["Санат", "Барлығы", "Сәтті", "Сәтсіз", "Уақыты, сек", "Іске қосылды"],
        [[c["title"], c["total"], c["passed"], c["failed"], _num(c["seconds"], 1), _when(c["run_at"])] for c in tests["categories"]], [34, 12, 11, 11, 13, 19]))  # fmt: skip
    if coverage:
        p(
            f"Код қамтуы pytest-cov арқылы өлшенді: негізгі бизнес-логика {_num(coverage['business'], 1)}%, QA құралдарымен қоса бүкіл backend {_num(coverage['total'], 1)}%. Бизнес-логикаға app/qa бумасынан басқа кодтың бәрі кіреді."
        )
        blocks.append(("table", "Файлдар бойынша қамту", ["Файл", "Жол саны", "Қамтылды", "%"],
            [[f["file"], f["statements"], f["covered"], _num(f["percent"], 1)] for f in coverage["files"]], [55, 15, 15, 15]))  # fmt: skip

    h1()
    p(
        ".github/workflows/test.yml файлы push және pull request кезінде іске қосылады. Кезеңдері: Checkout, Installation, Backend Lint, Frontend Lint, Type Checking, Unit Testing, Integration Testing, Security Analysis, Frontend Build, End-to-End, Test Report."
    )
    ci = summary["ci"]
    if not ci["connected"]:
        p(
            "Есеп жасалған сәтте жоба GitHub-қа қосылмаған, сондықтан workflow бұлтта іске қосылған жоқ. Оның командалары жергілікті компьютерде орындалады."
        )
    elif ci["last_run"]:
        p(
            f"GitHub репозиторийі: {ci['repository']}. Соңғы іске қосу нәтижесі: {ci['last_run']['conclusion'] or ci['last_run']['status']}."
        )
    else:
        p(f"GitHub репозиторийі: {ci['repository']}. Workflow нәтижесі әлі жоқ.")

    h1()
    p("Жобаны жасау және тексеру барысында мына мәселелер табылды.")
    blocks.append(("table", "Анықталған қателер", ["№", "Мәселе", "Қалай анықталды"],
        [[n, f["title"], f["detected"]] for n, f in enumerate(findings, 1)], [6, 37, 57]))  # fmt: skip
    h1()
    blocks.append(("table", "Түзетулер", ["№", "Мәселе", "Түзету жолы"],
        [[n, f["title"], f["fix"]] for n, f in enumerate(findings, 1)], [6, 37, 57]))  # fmt: skip

    h1()
    image(charts.get("tests"), "Санаттар бойынша тест саны")
    image(charts.get("load"), "Пайдаланушы саны өскендегі P95 және секундтағы сұраныс")
    image(charts.get("timeline"), "Ең жоғары жүктеме кезеңі: жауап уақыты және CPU")
    states = {
        "done": "Орындалды",
        "partial": "Ішінара",
        "failed": "Қате бар",
        "missing": "Нәтиже жоқ",
    }
    blocks.append(("table", "Бағалау критерийлері бойынша дәлелдер", ["№", "Критерий", "Ең жоғары балл", "Күйі", "Дәлел"],
        [[c["number"], c["title"], c["max_points"], states[c["status"]], c["evidence"]] for c in summary["criteria"]]
        + [["", "Барлығы", 100, "", "Баллды оқытушы қояды"]], [5, 29, 14, 15, 37]))  # fmt: skip

    h1()
    p(
        "Зертханалық жұмыс барысында брондаудың толық циклін орындайтын ақпараттық жүйе жасалды, оны тексеру сегіз бағыт бойынша ұйымдастырылды."
    )
    p(
        f"Автоматты тесттердің {tests['passed']}/{tests['total']} бөлігі сәтті өтті. {load_conclusion(stages, summary['load_limits'])}"
    )
    if any(
        c["name"] == "test_parallel_requests" and c["outcome"] == "passed" for c in summary["cases"]
    ):
        p(
            "Ең маңызды нәтиже: бір орынды екі адамның брондауы сервер кодында да, деректер қорында да тоқтатылады және бұл он қатар сұраныс жіберетін тестпен дәлелденген."
        )
    p(
        "Шектеулері: SQLite бір уақытта бір ғана жазу транзакциясын орындайды, кіру шектеуі бір процестің жадында сақталады. Жүйені кеңейту үшін PostgreSQL мен ортақ кэш қажет болады."
    )

    h1()
    for question, answer in QUESTIONS:
        blocks.append(("h2", question))
        p(answer)
    return blocks


def title_page() -> dict[str, Any]:
    return {
        "top": [
            "Оқу орны: ______________________________",
            "Кафедра: ______________________________",
        ],
        "kind": "№8 зертханалық жұмыс бойынша есеп",
        "project": "VIBRANIUM GAME HUB",
        "topic": "Компьютерлік клубты басқару және ойын компьютерлерін онлайн брондау ақпараттық жүйесін кешенді тестілеу",
        "people": [
            "Орындаған: Селбай Омар",
            "Тобы: ________________",
            "Қабылдаған: ________________",
        ],
        "year": str(utcnow().astimezone(club_tz()).year),
    }
