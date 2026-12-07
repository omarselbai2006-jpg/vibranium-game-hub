""".env.example негізінде .env жасайды. Бар .env файлына тиіспейді."""

import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
target = root / ".env"
if target.exists():
    print(".env бар, өзгертілмеді")
else:
    text = (root / ".env.example").read_text("utf-8")
    key = f"VGH_SECRET_KEY={secrets.token_urlsafe(48)}\n"
    target.write_text(text.replace("VGH_SECRET_KEY=\n", key), "utf-8")
    print(".env жасалды")
