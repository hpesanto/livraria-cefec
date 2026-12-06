from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Usuario
from ..schemas import LoginIn, SessaoOut, TrocaSenhaIn, UsuarioOut
from ..seguranca import (
    _HASH_FALSO,
    apagar_cookie,
    conferir_senha,
    criar_token,
    gerar_hash,
    gravar_cookie,
    limpar_falhas,
    registrar_falha,
    senha_fraca,
    usuario_logado,
    verificar_bloqueio,
)

router = APIRouter(prefix="/api/auth", tags=["login"])


@router.post("/login", response_model=SessaoOut)
def login(dados: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    chave = dados.login.strip().lower()
    verificar_bloqueio(chave)
    u = db.scalar(select(Usuario).where(Usuario.login == chave))
    senha_ok = conferir_senha(dados.senha, u.senha_hash if u else _HASH_FALSO)
    if not u or not senha_ok:
        registrar_falha(chave)
        raise HTTPException(401, "Usuário ou senha não conferem. Confira e tente de novo.")
    if not u.ativo:
        raise HTTPException(403, "Este acesso está desativado. Fale com o administrador.")
    limpar_falhas(chave)
    anterior = u.ultimo_acesso
    u.ultimo_acesso = datetime.now(timezone.utc)
    db.commit()
    token = criar_token(u)
    gravar_cookie(response, request, token)
    return SessaoOut(usuario=UsuarioOut.model_validate(u), ultimo_acesso_anterior=anterior, token=token)


@router.post("/logout", status_code=204)
def logout(response: Response):
    apagar_cookie(response)


@router.get("/eu", response_model=UsuarioOut)
def eu(u: Usuario = Depends(usuario_logado)):
    return u


@router.post("/trocar-senha", response_model=SessaoOut)
def trocar_senha(dados: TrocaSenhaIn, request: Request, response: Response,
                 u: Usuario = Depends(usuario_logado), db: Session = Depends(get_db)):
    if not conferir_senha(dados.senha_atual, u.senha_hash):
        raise HTTPException(422, "A senha atual não confere.")
    if dados.nova_senha == dados.senha_atual:
        raise HTTPException(422, "A nova senha precisa ser diferente da atual.")
    if erro := senha_fraca(dados.nova_senha):
        raise HTTPException(422, erro)
    u.senha_hash = gerar_hash(dados.nova_senha)
    u.deve_trocar_senha = False
    u.versao_sessao += 1  # derruba sessões abertas em outros aparelhos
    db.commit()
    token = criar_token(u)
    gravar_cookie(response, request, token)
    return SessaoOut(usuario=UsuarioOut.model_validate(u), token=token)
