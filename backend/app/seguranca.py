"""Login, sessões e permissões.

- Senhas com bcrypt.
- Sessão = JWT assinado, guardado em cookie httpOnly + SameSite=Strict (o JavaScript
  da página não consegue lê-lo e outros sites não conseguem usá-lo). Também aceita
  "Authorization: Bearer <token>", para o futuro app de celular.
- O token carrega a "versao_sessao" do usuário: trocar a senha ou desativar o usuário
  derruba as sessões abertas em outros aparelhos.
"""
import logging
import secrets
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import Perfil, Usuario

log = logging.getLogger("livraria.seguranca")

COOKIE = "sessao_cefec"
ALGORITMO = "HS256"

if settings.secret_key:
    _CHAVE = settings.secret_key
else:
    _CHAVE = secrets.token_urlsafe(48)
    log.warning("SECRET_KEY não definida no .env: usando chave temporária "
                "(as sessões caem sempre que a API reinicia).")


# ---------------------------------------------------------------- senhas
def gerar_hash(senha: str) -> str:
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()


def conferir_senha(senha: str, senha_hash: str) -> bool:
    try:
        return bcrypt.checkpw(senha.encode(), senha_hash.encode())
    except ValueError:
        return False


# Hash fixo para gastar o mesmo tempo quando o login não existe
# (não revela, pelo tempo de resposta, quais logins são válidos).
_HASH_FALSO = gerar_hash(secrets.token_hex(8))


def senha_fraca(senha: str) -> str | None:
    """Regras simples e amigáveis. Devolve a mensagem de erro, ou None se está ok."""
    if len(senha) < 8:
        return "A senha precisa ter pelo menos 8 caracteres."
    if senha.isdigit() or senha.isalpha():
        return "Misture letras e números na senha."
    return None


# ---------------------------------------------------------------- bloqueio por tentativas
_falhas: dict[str, tuple[int, float]] = {}  # login -> (erros seguidos, bloqueado até)


def verificar_bloqueio(login: str) -> None:
    erros, ate = _falhas.get(login, (0, 0.0))
    if ate > time.time():
        minutos = max(1, round((ate - time.time()) / 60))
        raise HTTPException(429, f"Muitas tentativas. Aguarde {minutos} minuto(s) e tente de novo.")


def registrar_falha(login: str) -> None:
    erros, _ = _falhas.get(login, (0, 0.0))
    erros += 1
    ate = time.time() + settings.bloqueio_minutos * 60 if erros >= settings.tentativas_login else 0.0
    _falhas[login] = (0 if ate else erros, ate)
    if ate:
        log.warning("Login '%s' bloqueado por %s min após %s tentativas", login,
                    settings.bloqueio_minutos, settings.tentativas_login)


def limpar_falhas(login: str) -> None:
    _falhas.pop(login, None)


# ---------------------------------------------------------------- token / cookie
def criar_token(u: Usuario) -> str:
    agora = datetime.now(timezone.utc)
    dados = {"sub": str(u.id), "v": u.versao_sessao, "iat": agora,
             "exp": agora + timedelta(hours=settings.sessao_horas)}
    return jwt.encode(dados, _CHAVE, algorithm=ALGORITMO)


def gravar_cookie(resposta, request: Request, token: str) -> None:
    resposta.set_cookie(COOKIE, token, max_age=settings.sessao_horas * 3600, httponly=True,
                        samesite="strict", secure=request.url.scheme == "https", path="/")


def apagar_cookie(resposta) -> None:
    resposta.delete_cookie(COOKIE, path="/")


def _token_da_requisicao(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.cookies.get(COOKIE)


def _nao_autenticado(msg: str = "Sua sessão terminou. Entre novamente.") -> HTTPException:
    return HTTPException(401, msg, headers={"WWW-Authenticate": "Bearer"})


# ---------------------------------------------------------------- dependências
def usuario_logado(request: Request, db: Session = Depends(get_db)) -> Usuario:
    """Qualquer usuário logado e ativo (pode estar com troca de senha pendente)."""
    token = _token_da_requisicao(request)
    if not token:
        raise _nao_autenticado("Entre com seu usuário e senha.")
    try:
        dados = jwt.decode(token, _CHAVE, algorithms=[ALGORITMO])
        uid, versao = int(dados["sub"]), int(dados.get("v", -1))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise _nao_autenticado()
    u = db.get(Usuario, uid)
    if not u or not u.ativo or u.versao_sessao != versao:
        raise _nao_autenticado()
    return u


def usuario_atual(u: Usuario = Depends(usuario_logado)) -> Usuario:
    """Usuário liberado para usar o sistema (já trocou a senha provisória)."""
    if u.deve_trocar_senha:
        raise HTTPException(403, "Troque sua senha provisória para continuar.")
    return u


def somente_admin(u: Usuario = Depends(usuario_atual)) -> Usuario:
    if u.perfil != Perfil.ADMIN:
        raise HTTPException(403, "Esta área é exclusiva do administrador.")
    return u


# ---------------------------------------------------------------- primeiro acesso
def criar_admin_inicial(db: Session) -> None:
    """Cria o primeiro administrador quando o banco ainda não tem usuários."""
    if db.query(Usuario.id).first():
        return
    senha = settings.admin_senha or secrets.token_urlsafe(9)
    db.add(Usuario(login=settings.admin_login.strip().lower(), nome=settings.admin_nome,
                   senha_hash=gerar_hash(senha), perfil=Perfil.ADMIN, deve_trocar_senha=True))
    db.commit()
    if settings.admin_senha:
        log.warning("Administrador inicial '%s' criado com a senha de ADMIN_SENHA (.env). "
                    "Ela deverá ser trocada no primeiro acesso.", settings.admin_login)
    else:
        log.warning("Administrador inicial criado -> usuário: %s  senha provisória: %s  "
                    "(troca obrigatória no primeiro acesso)", settings.admin_login, senha)
