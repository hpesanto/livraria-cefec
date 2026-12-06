"""Tela "Backup" (somente administrador): situação, histórico, arquivos e "backup agora".

A configuração (agenda, versões, destino, senha) fica no .env e é só exibida aqui.
"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from .. import backups
from ..models import Usuario
from ..seguranca import somente_admin

router = APIRouter(prefix="/api/backups", tags=["backup"], dependencies=[Depends(somente_admin)])


def _pasta():
    p = backups.pasta()
    if not p:
        raise HTTPException(503, "O backup não está configurado nesta instalação (BACKUP_DIR).")
    return p


@router.get("")
def situacao():
    _pasta()
    estado = backups.ler_estado()
    return {
        "servico_ativo": backups.servico_ativo(estado),
        "pedido_pendente": backups.pedido_pendente(),
        "saude": backups.situacao(),
        "config": estado.get("config"),
        "erro_config": estado.get("erro_config"),
        "proximas": estado.get("proximas") or [],
        "em_andamento": estado.get("em_andamento"),
        "ultimo": estado.get("ultimo"),
        "ultimo_sucesso": estado.get("ultimo_sucesso"),
        "historico": estado.get("historico") or [],
        "arquivos": backups.arquivos(),
    }


@router.post("/agora", status_code=202)
def backup_agora(usuario: Usuario = Depends(somente_admin)):
    p = _pasta()
    estado = backups.ler_estado()
    if not backups.servico_ativo(estado):
        raise HTTPException(503, "O serviço de backup está parado. Verifique o container 'backup'.")
    if estado.get("em_andamento") or backups.pedido_pendente():
        raise HTTPException(409, "Já existe um backup em andamento.")
    (p / ".pedido-backup").write_text(f"manual ({usuario.login})", encoding="utf-8")
    return {"mensagem": "Backup solicitado. Acompanhe o andamento nesta tela."}


@router.get("/arquivos/{nome}")
def baixar(nome: str):
    # só nomes no formato dos backups: impede "../" e qualquer outro arquivo
    if not backups.PADRAO.match(nome):
        raise HTTPException(404, "Arquivo não encontrado")
    caminho = _pasta() / "arquivos" / nome
    if not caminho.is_file():
        raise HTTPException(404, "Arquivo não encontrado")
    return FileResponse(caminho, filename=nome, media_type="application/octet-stream")
