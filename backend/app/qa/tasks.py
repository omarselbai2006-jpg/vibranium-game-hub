"""Рұқсат етілген тест тапсырмаларының бекітілген тізімі.

API тек осы жердегі id-ді қабылдайды; командалар мен аргументтер сырттан берілмейді.
"""

from dataclasses import dataclass

CATEGORIES = {
    "unit": "Unit тесттер",
    "api": "REST API интеграциясы",
    "database": "Деректер қоры",
    "auth": "Авторизация",
    "booking": "Брондау",
    "validation": "Валидация",
    "security": "Қауіпсіздік",
    "e2e": "End-to-End (Playwright)",
}


@dataclass(frozen=True)
class Stage:
    users: int
    seconds: int


STAGES = {
    5: Stage(5, 60),
    20: Stage(20, 120),
    50: Stage(50, 180),
    100: Stage(100, 180),
}

# Жүктемелік тест осы шектерден аспаса, өтті деп саналады.
MAX_P95_MS = 1000
MAX_ERROR_PERCENT = 1.0


@dataclass(frozen=True)
class Task:
    title: str
    description: str
    estimate: str
    categories: tuple[str, ...] = ()
    coverage: bool = False
    bandit: bool = False
    stages: tuple[int, ...] = ()


TASKS: dict[str, Task] = {
    "all": Task(
        "Барлық тесттер",
        "pytest пен Playwright тесттерінің бәрі, код қамтуы және Bandit талдауы",
        "2 минутқа дейін",
        categories=tuple(CATEGORIES),
        coverage=True,
        bandit=True,
    ),
    "unit": Task("Unit", "Бизнес-ережелер мен QA модулі", "15 сек", ("unit",)),
    "api": Task("REST API", "GET, POST, PUT, DELETE және HTTP кодтары", "15 сек", ("api",)),
    "database": Task(
        "Деректер қоры", "CRUD, rollback, бүтіндік, қосарлы бронға қарсы триггер", "10 сек",
        ("database",),
    ),
    "auth": Task("Авторизация", "Тіркелу, кіру, шығу, токендер", "10 сек", ("auth",)),
    "booking": Task("Брондау", "Баға, қиылысу, бас тарту, қатар сұраныс", "10 сек", ("booking",)),
    "validation": Task("Валидация", "Қате және бос деректер", "10 сек", ("validation",)),
    "security": Task(
        "Қауіпсіздік", "Қорғаныс тесттері және Bandit талдауы", "20 сек", ("security",), bandit=True
    ),
    "e2e": Task("End-to-End", "Chromium браузеріндегі толық сценарийлер", "1 минут", ("e2e",)),
    "load5": Task("5 пайдаланушы", "Locust, 1 минут", "1,5 минут", stages=(5,)),
    "load20": Task("20 пайдаланушы", "Locust, 2 минут", "2,5 минут", stages=(20,)),
    "load50": Task("50 пайдаланушы", "Locust, 3 минут", "3,5 минут", stages=(50,)),
    "load100": Task("100 пайдаланушы", "Locust, 3 минут", "3,5 минут", stages=(100,)),
    "load": Task(
        "Толық жүктеме", "Төрт кезең қатарынан: 5, 20, 50, 100", "10 минут", stages=tuple(STAGES)
    ),
}  # fmt: skip
