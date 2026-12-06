"""Cadastro de usuários (somente administrador)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Perfil, Usuario
from ..schemas import RedefinirSenhaIn, UsuarioCreate, UsuarioOut, UsuarioUpdate
from ..seguranca import gerar_hash, senha_fraca, somente_admin

router = APIRouter(prefix="/api/usuarios", tags=["usuários"], dependencies=[Depends(somente_admin)])


def _obter(db: Session, usuario_id: int) -> Usuario:
    u = db.get(Usuario, usuario_id)
    if not u:
        raise HTTPException(404, "Usuário não encontrado")
    return u


def _admins_ativos(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Usuario)
                     .where(Usuario.perfil == Perfil.ADMIN, Usuario.ativo.is_(True)))


@router.get("", response_model=list[UsuarioOut])
def listar(db: Session = Depends(get_db)):
    return db.scalars(select(Usuario).order_by(Usuario.ativo.desc(), Usuario.nome)).all()


@router.post("", response_model=UsuarioOut, status_code=201)
def criar(dados: UsuarioCreate, db: Session = Depends(get_db)):
    login = dados.login.strip().lower()
    if db.scalar(select(Usuario).where(Usuario.login == login)):
        raise HTTPException(409, f"Já existe um usuário com o login '{login}'.")
    if erro := senha_fraca(dados.senha_provisoria):
        raise HTTPException(422, erro)
    u = Usuario(login=login, nome=dados.nome.strip(), perfil=dados.perfil,
                senha_hash=gerar_hash(dados.senha_provisoria), deve_trocar_senha=True)
    db.add(u)
    db.commit()
    return u


@router.put("/{usuario_id}", response_model=UsuarioOut)
def atualizar(usuario_id: int, dados: UsuarioUpdate, db: Session = Depends(get_db),
              eu: Usuario = Depends(somente_admin)):
    u = _obter(db, usuario_id)
    campos = dados.model_dump(exclude_unset=True)
    perde_admin = (u.perfil == Perfil.ADMIN and u.ativo and
                   (campos.get("perfil", Perfil.ADMIN) != Perfil.ADMIN or campos.get("ativo") is False))
    if perde_admin and _admins_ativos(db) <= 1:
        raise HTTPException(409, "É preciso manter pelo menos um administrador ativo.")
    if u.id == eu.id and campos.get("ativo") is False:
        raise HTTPException(409, "Você não pode desativar o seu próprio acesso.")
    for k, v in campos.items():
        setattr(u, k, v.strip() if isinstance(v, str) else v)
    if campos.get("ativo") is False or "perfil" in campos:
        u.versao_sessao += 1  # aplica a mudança imediatamente (encerra sessões abertas)
    db.commit()
    return u


@router.post("/{usuario_id}/redefinir-senha", response_model=UsuarioOut)
def redefinir_senha(usuario_id: int, dados: RedefinirSenhaIn, db: Session = Depends(get_db)):
    """Para quem esqueceu a senha: o admin define uma provisória, trocada no próximo acesso."""
    u = _obter(db, usuario_id)
    if erro := senha_fraca(dados.senha_provisoria):
        raise HTTPException(422, erro)
    u.senha_hash = gerar_hash(dados.senha_provisoria)
    u.deve_trocar_senha = True
    u.versao_sessao += 1
    db.commit()
    return u
