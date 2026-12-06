from alembic import context
from sqlalchemy import engine_from_config, pool

from app import models  # noqa: F401  (registra as tabelas no metadata)
from app.config import settings
from app.db import Base

config = context.config
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(url=settings.database_url, target_metadata=target_metadata,
                      literal_binds=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    conexao = config.attributes.get("connection")
    if conexao is None:
        engine = engine_from_config({"sqlalchemy.url": settings.database_url}, prefix="sqlalchemy.",
                                    poolclass=pool.NullPool)
        with engine.connect() as conexao:
            _rodar(conexao)
    else:
        _rodar(conexao)


def _rodar(conexao) -> None:
    # render_as_batch: permite ALTER TABLE também no SQLite (usado nos testes)
    context.configure(connection=conexao, target_metadata=target_metadata, render_as_batch=True,
                      compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
