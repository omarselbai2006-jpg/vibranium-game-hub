# VIBRANIUM GAME HUB

Компьютерлік клубты басқару және ойын орындарын онлайн брондау жүйесі. №8 зертханалық жұмыс, авторы Селбай Омар. Интерфейс пен құжат тілі қазақша, валюта ₸.

## Архитектура

- `frontend/`: React, TypeScript, Vite, Tailwind, shadcn/ui. Дерек тек `/api` арқылы келеді.
- `backend/app/`: FastAPI. `routers/` HTTP қабаты, `bookings.py` брондау ережелері, `models.py` және `database.py` дерекқор, `seed.py` демо деректер.
- `backend/app/qa/`: рұқсат етілген тест тапсырмалары, оқшау сервер, нәтиже жинау, есеп.
- `backend/migrations/`: Alembic. Қосарлы бронға тыйым салатын SQL триггерлер осында.
- `tests/`, `load_tests/`: pytest, Playwright, Locust.
- `docs/architecture.json`, `docs/findings.json`, `docs/speech.md`: интерфейс пен есепке ортақ мазмұн.
- `reports/runs/*.json`: нақты тест нәтижелері, тек `app.qa` жазады.

## Командалар

| Әрекет | Команда |
|---|---|
| Орнату, іске қосу, тоқтату | `setup.bat`, `start.bat`, `stop.bat` |
| Барлық тест / бір санат / жүктеме | `run_tests.bat`, `run_tests.bat api`, `run_tests.bat load` |
| Python тексеруі | `.venv\Scripts\ruff check .`, `ruff format --check .`, `mypy` |
| Frontend тексеруі | `npm run lint --prefix frontend`, `npm run build --prefix frontend` |
| Есеп (`backend` ішінен) | `..\.venv\Scripts\python -m app.qa.report` |

## Ережелер

- Жазу сұраныстары `WriteDb` тәуелділігін қолданады (`BEGIN IMMEDIATE`). Бағаны, бос орынды және рөлді сервер шешеді.
- Уақыт базада UTC, интерфейсте Asia/Almaty. SQLAlchemy бағаны `UTCDateTime`.
- Модель өзгерсе, жаңа Alembic миграциясы жазылады. `backend/data` ішіндегі базаны өшірмеңіз.
- Тест нәтижесін, CI күйін немесе баллды қолдан жазуға болмайды. Нәтиже жоқ болса, «нәтиже жоқ» деп көрсетіледі.
- QA тапсырмалары `qa/tasks.py` тізімінен ғана іске қосылады, тек әкімшіге, тек development режимінде. Команда немесе аргумент сырттан қабылданбайды.
- Жүктеме тек 127.0.0.1 адресіндегі оқшау серверге беріледі.
- `.env` Git-ке түспейді. Төлем демонстрациялық, нақты жеке деректер қолданылмайды.
- Тәуелділік қосылса, `requirements*.in` және бекітілген `requirements*.txt` бірге жаңарады.

## Аяқталу критерийлері

1. ruff, mypy, ESLint, TypeScript, Bandit ескертусіз өтеді.
2. `run_tests.bat` толық сәтті, бизнес-логика қамтуы кемінде 80%.
3. Өзгерген бет браузерде 1440 және 375 пиксель енде қаралған, консольде қате жоқ.
4. Нәтиже өзгерсе, есеп пен скриншоттар жаңартылған.
