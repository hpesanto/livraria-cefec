"""Aplica as migrações do Alembic quando a API inicia."""
import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from .db import engine

log = logging.getLogger("livraria.migracoes")
BACKEND = Path(__file__).resolve().parent.parent
REVISAO_MVP = "0001"  # esquema que o MVP criava com create_all, antes do Alembic


def configuracao_alembic() -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    return cfg


def migrar() -> None:
    cfg = configuracao_alembic()
    with engine.begin() as conexao:
        cfg.attributes["connection"] = conexao
        tabelas = set(inspect(conexao).get_table_names())
        if "livros" in tabelas and "alembic_version" not in tabelas:
            # Banco criado pelo MVP: marca como já estando na revisão inicial
            log.info("Banco existente sem controle de versão: marcando revisão %s", REVISAO_MVP)
            command.stamp(cfg, REVISAO_MVP)
        command.upgrade(cfg, "head")
