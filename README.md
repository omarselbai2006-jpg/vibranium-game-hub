# VIBRANIUM GAME HUB

Компьютерлік клубты басқару және ойын компьютерлерін онлайн брондау жүйесі. №8 зертханалық жұмыс. Орындаған: Селбай Омар.

![Басты бет](screenshots/01-home.png)

## Windows жүйесінде іске қосу

Қажет: [Python 3.12](https://www.python.org/downloads/) және [Node.js 24](https://nodejs.org/).

1. `setup.bat`: кітапханаларды орнатады, `.env` пен деректер қорын жасайды. Бір рет іске қосылады.
2. `start.bat`: Backend пен Frontend серверлерін қосып, http://127.0.0.1:5173 бетін ашады.
3. `stop.bat`: серверлерді тоқтатады.

API құжаттамасы: http://127.0.0.1:8000/api/docs

Демо аккаунттар (әкімші мен ойыншы) және олардың құпиясөздері `.env.example` файлында. Олар тек жергілікті көрсетілімге арналған.

## Мүмкіндіктер

- 30 орынның интерактивті картасы: STANDARD (500 ₸/сағ), PRO (800 ₸/сағ), VIBRANIUM VIP (1 500 ₸/сағ)
- Онлайн брондау, қосарлы броннан қорғау, демонстрациялық төлем
- 10 ойын каталогы, жеке кабинет, әкімші панелі
- QA Testing Center: нақты тесттер, нәтиже тарихы, PDF және DOCX есеп
- «Жобаны қорғау» презентациясы, сөйлеу мәтіні [docs/speech.md](docs/speech.md)

## Тесттер

```
run_tests.bat            барлық тест, қамту және Bandit
run_tests.bat api        бір санат: unit, api, database, auth, booking, validation, security, e2e
run_tests.bat load       Locust: 5, 20, 50, 100 пайдаланушы, шамамен 9,5 минут
```

Тесттер уақытша базада орындалады. Жүктеме 127.0.0.1 адресіндегі бөлек серверге беріледі (2 ядро, 1024 МБ RAM), Ctrl+C немесе интерфейстегі батырма оны тоқтатады. Нәтижелер `reports/runs` бумасында, есеп `reports/report.pdf` және `reports/report.docx`.

## GitHub Actions қосу

Workflow дайын: `.github/workflows/test.yml`. Репозиторий қосылғанша QA Center «Қосылмаған» күйін көрсетеді.

```
git init -b main
git add .
git commit -m "VIBRANIUM GAME HUB"
git remote add origin https://github.com/АККАУНТ/РЕПОЗИТОРИЙ.git
git push -u origin main
```

## Құрылым

```
frontend/            React интерфейсі
backend/             FastAPI, дерекқор, миграциялар, QA модулі
tests/               pytest және Playwright
load_tests/          Locust сценарийі
docs/                архитектура, табылған қателер, қорғау сөзі
reports/             тест нәтижелері және есеп
screenshots/         нақты скриншоттар
scripts/             іске қосу және скриншот скрипттері
.github/workflows/   CI
.claude/skills/      жобаның жергілікті Skills
```

## Шектеулері

- SQLite бір уақытта бір жазу транзакциясын орындайды.
- Кіру әрекеттерін шектеу бір процестің жадында сақталады.
- Сайт жергілікті компьютерге арналған, HTTPS және нақты төлем жоқ.
