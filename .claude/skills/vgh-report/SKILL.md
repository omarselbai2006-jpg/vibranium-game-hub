---
name: vgh-report
description: Regenerate or edit the Kazakh lab report (reports/report.pdf and reports/report.docx) and the screenshots used in it. Use when results, report text or the interface changed.
---

# Есеп

1. Тест нәтижелерін жаңартыңыз (vgh-testing skill).
2. Интерфейс өзгерсе: `npm run build --prefix frontend`, backend-ті 8000 портында іске қосып, `.venv\Scripts\python scripts\screenshots.py`.
3. `backend` бумасынан: `..\.venv\Scripts\python -m app.qa.report`.
4. PDF беттерін ашып қараңыз: ә ғ қ ң ө ұ ү һ і әріптері, кесте шеті, сурет өлшемі.

Мәтін `backend/app/qa/report_content.py` ішінде, екі пішім де содан жасалады. Архитектура `docs/architecture.json`, табылған қателер `docs/findings.json` файлынан алынады. Тест сандарын мәтінге қолмен жазбаңыз, олар `build_summary()` нәтижесінен келеді. Баллды жүйе қоймайды, оқытушы қояды.
