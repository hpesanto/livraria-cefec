"""Health check: situação de cada parte do sistema (rodapé da tela e Docker).

Público (sem login), para aparecer também na tela de entrada. Não expõe dados
sensíveis: só se cada componente responde e em quanto tempo.

- HTTP 200 quando servidor e banco estão ok (mesmo que a internet falhe: o balcão
  continua vendendo; só a sugestão de dados pelo ISBN fica indisponível).
- HTTP 503 quando o banco não responde (o Docker marca o container como "unhealthy").
"""
import os
import shutil
import time
from datetime import datetime, timezone

import httpx
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import APIRouter, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import text

from .. import backups
from ..config import settings
from ..db import engine
from ..migracoes import configuracao_alembic

router = APIRouter(tags=["saúde"])

OK, LENTO, FALHA, AVISO = "ok", "lento", "falha", "aviso"
_INICIO = time.time()
_cache_internet: dict = {"em": 0.0, "resultado": None}


def _ms(t0: float) -> int:
    return round((time.perf_counter() - t0) * 1000)


def _banco() -> dict:
    t0 = time.perf_counter()
    try:
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
            atual = MigrationContext.configure(c).get_current_revision()
        latencia = _ms(t0)
        head = ScriptDirectory.from_config(configuracao_alembic()).get_current_head()
        if atual != head:
            return {"status": AVISO, "detalhe": f"Atualização do banco pendente ({atual} → {head})",
                    "latencia_ms": latencia}
        status = LENTO if latencia > 500 else OK
        return {"status": status, "detalhe": "Conectado" if status == OK else "Respondendo devagar",
                "latencia_ms": latencia}
    except Exception:
        return {"status": FALHA, "detalhe": "Sem conexão com o banco de dados", "latencia_ms": _ms(t0)}


def _armazenamento() -> dict:
    pasta = settings.upload_dir
    try:
        livre_gb = shutil.disk_usage(pasta).free / 1024 ** 3
    except OSError:
        return {"status": FALHA, "detalhe": "Pasta de fotos indisponível"}
    if not os.access(pasta, os.W_OK):
        return {"status": FALHA, "detalhe": "Sem permissão para gravar fotos"}
    if livre_gb < 1:
        return {"status": AVISO, "detalhe": f"Pouco espaço livre: {livre_gb:.1f} GB"}
    return {"status": OK, "detalhe": f"{livre_gb:.0f} GB livres"}


async def _internet() -> dict:
    """Alcança as fontes de ISBN? Resultado guardado por 5 min para não pesar."""
    if not settings.verificar_internet:
        return {"status": OK, "detalhe": "Verificação desativada"}
    agora = time.monotonic()
    if _cache_internet["resultado"] and agora - _cache_internet["em"] < 300:
        return _cache_internet["resultado"]
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=4, follow_redirects=True) as c:
            r = await c.head("https://brasilapi.com.br/")
        latencia = _ms(t0)
        if r.status_code >= 500:
            res = {"status": AVISO, "detalhe": "Serviço de ISBN instável", "latencia_ms": latencia}
        else:
            lento = latencia > 2000
            res = {"status": LENTO if lento else OK,
                   "detalhe": "Internet lenta" if lento else "Consulta de ISBN disponível", "latencia_ms": latencia}
    except httpx.HTTPError:
        res = {"status": FALHA, "detalhe": "Sem internet: sugestão de dados pelo ISBN indisponível",
               "latencia_ms": _ms(t0)}
    _cache_internet.update(em=agora, resultado=res)
    return res


@router.get("/api/health")
async def health(response: Response):
    t0 = time.perf_counter()
    banco = await run_in_threadpool(_banco)  # consulta síncrona fora do loop
    componentes = [
        {"id": "banco", "nome": "Banco de dados", **banco},
        {"id": "armazenamento", "nome": "Fotos", **await run_in_threadpool(_armazenamento)},
        {"id": "internet", "nome": "Internet", **await _internet()},
    ]
    backup = await run_in_threadpool(backups.situacao)  # nunca derruba o health (sem 503)
    if backup:
        componentes.append({"id": "backup", "nome": "Backup", **backup})
    componentes.insert(0, {"id": "servidor", "nome": "Servidor", "status": OK,
                           "detalhe": "Respondendo", "latencia_ms": _ms(t0)})
    estados = {c["status"] for c in componentes}
    if banco["status"] == FALHA:
        geral = FALHA
        response.status_code = 503
    elif estados - {OK}:
        geral = AVISO
    else:
        geral = OK
    return {
        "status": geral,
        "versao": os.environ.get("APP_VERSAO", "0.3.0"),
        "no_ar_desde": datetime.fromtimestamp(_INICIO, timezone.utc),
        "verificado_em": datetime.now(timezone.utc),
        "componentes": componentes,
    }
