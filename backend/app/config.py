"""Қолданба баптаулары. Барлық мәндер .env файлынан немесе орта айнымалыларынан оқылады."""

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VGH_", env_file=ROOT / ".env", extra="ignore")

    env: Literal["development", "test", "production"] = "development"
    secret_key: str = Field(default="")
    database_url: str = f"sqlite:///{(ROOT / 'backend' / 'data' / 'vibranium.db').as_posix()}"
    access_token_minutes: int = 60 * 12
    cors_origins: list[str] = ["http://127.0.0.1:5173", "http://localhost:5173"]
    timezone: str = "Asia/Almaty"
    login_max_failures: int = 5
    login_lock_seconds: int = 300
    # Демо аккаунттардың құпиясөздері. Бос болса, seed кездейсоқ мән жасап, консольге шығарады.
    demo_admin_password: str = ""
    demo_user_password: str = ""

    @model_validator(mode="after")
    def check_secret(self) -> "Settings":
        if self.secret_key and len(self.secret_key) < 32:
            raise ValueError("VGH_SECRET_KEY кемінде 32 таңбадан тұруы керек")
        if not self.secret_key:
            if self.env == "production":
                raise ValueError("production режимінде VGH_SECRET_KEY міндетті")
            # Кілт берілмесе, процесс өміріне ғана жарамды кездейсоқ кілт жасалады.
            self.secret_key = secrets.token_urlsafe(48)
        return self

    @property
    def qa_runner_enabled(self) -> bool:
        """Тесттерді интерфейстен іске қосу тек жергілікті әзірлеу режимінде рұқсат етіледі."""
        return self.env == "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()
