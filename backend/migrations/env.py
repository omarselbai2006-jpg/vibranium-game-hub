from alembic import context

from app import models  # noqa: F401  модельдер metadata-ға тіркеледі
from app.database import Base, write_engine


def run() -> None:
    if context.is_offline_mode():
        raise SystemExit("Offline режим қолданылмайды")
    with write_engine.connect() as connection:
        context.configure(
            connection=connection, target_metadata=Base.metadata, render_as_batch=True
        )
        with context.begin_transaction():
            context.run_migrations()


run()
