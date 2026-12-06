"""Leitura da situação do serviço de backup (container "backup").

O serviço grava /backups/estado.json; a API só lê esse arquivo e, para "backup agora",
deixa um pedido em /backups/.pedido-backup. Nenhuma senha passa por aqui.
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import settings

PADRAO = re.compile(r"^livraria-\d{4}-\d{2}-\d{2}_\d{6}(-[a-z]+)?\.tar\.gz(\.gpg)?$")
PULSO_MAX = timedelta(minutes=2)       # o serviço atualiza o estado a cada ~30 s
FOLGA = timedelta(hours=2)             # tolerância além do intervalo da agenda


def pasta() -> Path | None:
    return Path(settings.backup_dir) if settings.backup_dir else None


def ler_estado() -> dict:
    p = pasta()
    if not p:
        return {}
    try:
        return json.loads((p / "estado.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _data(valor) -> datetime | None:
    try:
        d = datetime.fromisoformat(valor)
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def servico_ativo(estado: dict, agora: datetime | None = None) -> bool:
    pulso = _data(estado.get("servico_atualizado_em"))
    return bool(pulso and (agora or datetime.now(timezone.utc)) - pulso < PULSO_MAX)


def pedido_pendente() -> bool:
    p = pasta()
    return bool(p and (p / ".pedido-backup").exists())


def arquivos() -> list[dict]:
    p = pasta()
    if not p or not (p / "arquivos").is_dir():
        return []
    itens = []
    for f in (p / "arquivos").iterdir():
        if PADRAO.match(f.name) and f.is_file():
            st = f.stat()
            itens.append({"nome": f.name, "tamanho": st.st_size,
                          "criado_em": datetime.fromtimestamp(st.st_mtime, timezone.utc),
                          "criptografado": f.name.endswith(".gpg"),
                          "seguranca": "-seguranca" in f.name})
    return sorted(itens, key=lambda i: i["nome"], reverse=True)


def _intervalo(estado: dict) -> timedelta:
    """Intervalo entre execuções agendadas (das próximas datas calculadas pelo serviço)."""
    prox = [d for d in (_data(x) for x in estado.get("proximas") or []) if d]
    if len(prox) >= 2:
        return prox[1] - prox[0]
    return timedelta(days=1)


def _ha(delta: timedelta) -> str:
    s = int(delta.total_seconds())
    if s < 3600:
        return f"há {max(1, s // 60)} min"
    if s < 48 * 3600:
        return f"há {s // 3600} h"
    return f"há {s // 86400} dias"


def situacao(agora: datetime | None = None) -> dict | None:
    """Componente "backup" do health check. None quando o backup não está configurado."""
    if not pasta():
        return None
    agora = agora or datetime.now(timezone.utc)
    estado = ler_estado()
    if not estado:
        return {"status": "aviso", "detalhe": "Serviço de backup ainda não iniciou"}
    if estado.get("erro_config"):
        return {"status": "falha", "detalhe": "Configuração do backup inválida (veja a tela Backup)"}
    if not servico_ativo(estado, agora):
        return {"status": "falha", "detalhe": "Serviço de backup parado"}
    andamento = estado.get("em_andamento")
    if andamento:
        return {"status": "ok", "detalhe": f"Backup em andamento: {andamento.get('etapa', '')}".rstrip(": ")}
    ultimo = estado.get("ultimo") or {}
    if ultimo.get("status") == "falha":
        return {"status": "falha", "detalhe": "O último backup falhou (veja a tela Backup)"}
    sucesso = estado.get("ultimo_sucesso") or {}
    fim = _data(sucesso.get("fim"))
    if not fim:
        return {"status": "aviso", "detalhe": "Nenhum backup feito ainda"}
    idade = agora - fim
    if idade > _intervalo(estado) + FOLGA:
        return {"status": "aviso", "detalhe": f"Backup atrasado: o último foi {_ha(idade)}"}
    if not (estado.get("config") or {}).get("destino"):
        return {"status": "aviso", "detalhe": f"Último backup {_ha(idade)}, só neste computador (configure a nuvem)"}
    return {"status": "ok", "detalhe": f"Último backup {_ha(idade)}, enviado à nuvem"}
