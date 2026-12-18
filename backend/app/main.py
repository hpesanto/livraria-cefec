import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import SessionLocal
from .migracoes import migrar
from .routers import auth, backups, estoque, livros, mensagens, relatorios, saude, usuarios, vendas
from .seguranca import criar_admin_inicial, somente_admin, usuario_atual

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    migrar()  # Alembic: cria/atualiza as tabelas
    with SessionLocal() as db:
        criar_admin_inicial(db)
    yield


app = FastAPI(title="Livraria Leopoldo Machado", version="0.3.0", lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None,
              description="Cadastro, estoque e vendas da Livraria Leopoldo Machado, do CEFEC")

app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins.split(","),
                   allow_methods=["*"], allow_headers=["*"])

# Públicas: login. Operador e administrador: balcão. Só administrador: relatórios e usuários.
app.include_router(saude.router)
app.include_router(auth.router)
app.include_router(livros.router, dependencies=[Depends(usuario_atual)])
app.include_router(estoque.router, dependencies=[Depends(usuario_atual)])
app.include_router(vendas.router, dependencies=[Depends(usuario_atual)])
app.include_router(relatorios.router, dependencies=[Depends(somente_admin)])
app.include_router(usuarios.router)
app.include_router(mensagens.router)  # sorteio público (login); cadastro só administrador
app.include_router(backups.router)    # só administrador

# Fotos das capas: públicas (servirão também a um futuro catálogo no site)
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
app.mount("/api/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")
