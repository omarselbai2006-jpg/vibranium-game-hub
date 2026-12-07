---
name: vgh-testing
description: Run, add or debug tests of VIBRANIUM GAME HUB (pytest, Playwright, Locust, Bandit) and record the results shown in the QA Testing Center. Use after any backend, frontend or test change.
---

# Тестілеу

1. Жылдам тексеру (түбірлік бумада): `.venv\Scripts\python -m pytest tests --ignore=tests/test_e2e.py -q`
2. Frontend өзгерсе, алдымен `npm run build --prefix frontend`, содан кейін `.venv\Scripts\python -m pytest tests/test_e2e.py`. E2E тесттері `frontend/dist` құрастырмасын ашады.
3. QA Center көрсететін нәтижені жаңарту (`backend` бумасынан): `..\.venv\Scripts\python -m app.qa all`. Жүктеме: `-m app.qa load`, шамамен 9,5 минут. Ол кезде компьютерде ауыр жұмыс істемеңіз, өлшем бұрмаланады.
4. Нәтиже `reports/runs/*.json` файлына түседі. Бұл файлдарды қолмен өзгертпеңіз.

## Жаңа тест

- Файл атауы санатты анықтайды: `tests/test_<санат>.py`. Санаттар тізімі `backend/app/qa/tasks.py` ішінде.
- Docstring бірінші жолы интерфейс пен есепте тест атауы болып шығады, сондықтан қазақша және қысқа жазыңыз.
- HTTP сұранысын `check` fixture арқылы жіберіңіз: method, endpoint, күтілген және нақты код, уақыт сақталады.
- Бір күтілетін код көрсетіңіз. «401 немесе 422» сияқты жұмсақ тексеру қатені жасырады.
- Жүктеме тек `app.qa.server.isolated_server` көтерген 127.0.0.1 серверіне беріледі.
