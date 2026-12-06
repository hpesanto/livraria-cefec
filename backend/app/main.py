import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import Base, engine
from .routers import estoque, livros, relatorios, vendas

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # MVP: cria as tabelas automaticamente. Próximo passo: migrações com Alembic.
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Livraria CEFEC", version="0.1.0", lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None,
              description="Cadastro, estoque e vendas da livraria espírita do CEFEC")

app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins.split(","),
                   allow_methods=["*"], allow_headers=["*"])

app.include_router(livros.router)
app.include_router(estoque.router)
app.include_router(vendas.router)
app.include_router(relatorios.router)

Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
app.mount("/api/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")


@app.get("/api/health")
def health():
    return {"status": "ok"}
