"""Funções comuns ao serviço de backup e à restauração."""
import hashlib
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(os.environ.get("BACKUP_DIR", "/backups"))
ARQUIVOS = BASE / "arquivos"
ESTADO = BASE / "estado.json"
PEDIDO = BASE / ".pedido-backup"
UPLOADS = Path(os.environ.get("UPLOADS_DIR", "/dados/uploads"))
FUSO = ZoneInfo(os.environ.get("TZ", "America/Sao_Paulo"))
BANCO = os.environ.get("PGDATABASE", "livraria")
# livraria-2026-12-06_220000.tar.gz[.gpg]  (sufixo opcional: -seguranca)
PADRAO = re.compile(r"^livraria-\d{4}-\d{2}-\d{2}_\d{6}(-[a-z]+)?\.tar\.gz(\.gpg)?$")


class Falha(Exception):
    """Erro com mensagem amigável para a tela do administrador."""


def agora() -> datetime:
    return datetime.now(FUSO)


def config() -> dict:
    return {
        "agenda": (os.environ.get("BACKUP_AGENDA") or "0 22 * * *").strip(),
        "manter_local": max(1, int(os.environ.get("BACKUP_MANTER_LOCAL") or 7)),
        "manter_nuvem": max(1, int(os.environ.get("BACKUP_MANTER_NUVEM") or 30)),
        "destino": (os.environ.get("BACKUP_DESTINO") or "").strip().rstrip("/"),
        "senha": os.environ.get("BACKUP_SENHA") or "",
        "verificar": (os.environ.get("BACKUP_VERIFICAR") or "true").lower() != "false",
    }


def rodar(cmd: list, entrada: str | None = None, erro: str | None = None) -> str:
    """Executa um comando; em caso de erro, mostra só o fim da saída (sem senhas)."""
    r = subprocess.run([str(c) for c in cmd], input=entrada, capture_output=True, text=True)
    if r.returncode != 0:
        detalhe = (r.stderr or r.stdout).strip().splitlines()[-3:]
        raise Falha(f"{erro or cmd[0]}: {' '.join(detalhe)}")
    return r.stdout


def sql(consulta: str, banco: str = BANCO) -> str:
    return rodar(["psql", "-X", "-At", "-v", "ON_ERROR_STOP=1", "-d", banco, "-c", consulta],
                 erro="Consulta ao banco").strip()


def contar_tabelas(banco: str = BANCO) -> dict:
    tabelas = sql("SELECT table_name FROM information_schema.tables "
                  "WHERE table_schema='public' AND table_type='BASE TABLE' ORDER BY 1", banco).split()
    return {t: int(sql(f'SELECT count(*) FROM "{t}"', banco)) for t in tabelas}


def versao_banco(banco: str = BANCO) -> str | None:
    try:
        return sql("SELECT version_num FROM alembic_version", banco) or None
    except Falha:
        return None


def sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def criptografar(origem: Path, destino: Path, senha: str) -> None:
    rodar(["gpg", "--batch", "--yes", "--pinentry-mode", "loopback", "--passphrase-fd", "0",
           "--symmetric", "--cipher-algo", "AES256", "-o", destino, origem],
          entrada=senha, erro="Criptografia")


def descriptografar(origem: Path, destino: Path, senha: str) -> None:
    if not senha:
        raise Falha("Este backup é criptografado: defina BACKUP_SENHA no .env com a senha usada ao gerá-lo.")
    rodar(["gpg", "--batch", "--yes", "--pinentry-mode", "loopback", "--passphrase-fd", "0",
           "-o", destino, "--decrypt", origem], entrada=senha,
          erro="Não foi possível abrir o backup (senha BACKUP_SENHA incorreta?)")


def ler_estado() -> dict:
    try:
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def gravar_estado(estado: dict) -> None:
    BASE.mkdir(parents=True, exist_ok=True)
    tmp = ESTADO.with_suffix(".tmp")
    tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    os.chmod(tmp, 0o644)
    tmp.replace(ESTADO)


def backups_locais() -> list[Path]:
    """Arquivos de backup locais, do mais novo para o mais antigo."""
    if not ARQUIVOS.exists():
        return []
    return sorted((p for p in ARQUIVOS.iterdir() if PADRAO.match(p.name)), key=lambda p: p.name, reverse=True)
