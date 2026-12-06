"""Mensagens de acolhida da tela de login.

- GET /api/mensagens/aleatoria: pública (a tela de login ainda não tem sessão).
- Cadastro, edição, ativação e exclusão: somente administrador.
"""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Mensagem
from ..schemas import MensagemIn, MensagemOut, MensagemPublica
from ..seguranca import somente_admin

router = APIRouter(prefix="/api/mensagens", tags=["mensagens"])


def _limpar(dados: MensagemIn) -> dict:
    campos = dados.model_dump()
    for k in ("texto", "autor", "fonte"):
        if isinstance(campos[k], str):
            campos[k] = campos[k].strip() or None
    if not campos["texto"]:
        raise HTTPException(422, "Escreva o texto da mensagem.")
    return campos


def _obter(db: Session, mensagem_id: int) -> Mensagem:
    m = db.get(Mensagem, mensagem_id)
    if not m:
        raise HTTPException(404, "Mensagem não encontrada")
    return m


@router.get("/aleatoria", response_model=MensagemPublica | None)
def aleatoria(response: Response, db: Session = Depends(get_db)):
    """Uma mensagem ativa, sorteada. Sem mensagens ativas, devolve null."""
    response.headers["Cache-Control"] = "no-store"
    return db.scalar(select(Mensagem).where(Mensagem.ativa.is_(True)).order_by(func.random()).limit(1))


@router.get("", response_model=list[MensagemOut], dependencies=[Depends(somente_admin)])
def listar(db: Session = Depends(get_db)):
    return db.scalars(select(Mensagem).order_by(Mensagem.ativa.desc(), Mensagem.id)).all()


@router.post("", response_model=MensagemOut, status_code=201, dependencies=[Depends(somente_admin)])
def criar(dados: MensagemIn, db: Session = Depends(get_db)):
    m = Mensagem(**_limpar(dados))
    db.add(m)
    db.commit()
    return m


@router.put("/{mensagem_id}", response_model=MensagemOut, dependencies=[Depends(somente_admin)])
def atualizar(mensagem_id: int, dados: MensagemIn, db: Session = Depends(get_db)):
    m = _obter(db, mensagem_id)
    for k, v in _limpar(dados).items():
        setattr(m, k, v)
    db.commit()
    return m


@router.delete("/{mensagem_id}", status_code=204, dependencies=[Depends(somente_admin)])
def excluir(mensagem_id: int, db: Session = Depends(get_db)):
    db.delete(_obter(db, mensagem_id))
    db.commit()
