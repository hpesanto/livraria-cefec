import io
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from PIL import Image, ImageOps
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..config import settings
from ..db import get_db
from ..models import ItemEstoque, Livro, Usuario
from ..schemas import LivroCreate, LivroOut, LivroUpdate, SugestaoLivro
from ..seguranca import somente_admin, usuario_atual
from ..services import consulta_isbn
from ..services.estoque import registrar_entrada
from ..services.isbn import normalizar_isbn
from ..services.texto import normalizar, texto_busca

router = APIRouter(prefix="/api", tags=["livros"])


def _obter(db: Session, livro_id: int) -> Livro:
    livro = db.get(Livro, livro_id, options=[selectinload(Livro.itens_estoque)])
    if not livro:
        raise HTTPException(404, "Livro não encontrado")
    return livro


def _isbn_ou_erro(valor: str | None) -> str | None:
    if not valor:
        return None
    isbn = normalizar_isbn(valor)
    if not isbn:
        raise HTTPException(422, f"ISBN inválido: {valor}")
    return isbn


@router.get("/isbn/{codigo}", response_model=SugestaoLivro)
async def consultar_isbn(codigo: str, db: Session = Depends(get_db)):
    """Lê o código de barras/ISBN e sugere os dados cadastrais a partir da internet."""
    isbn = _isbn_ou_erro(codigo)
    existente = db.scalar(select(Livro).where(Livro.isbn == isbn))
    if existente:
        # Já está no catálogo: devolve os dados locais (não precisa ir à internet)
        return SugestaoLivro(isbn=isbn, encontrado=True, fontes=["Catálogo CEFEC"],
                             livro_existente_id=existente.id,
                             **{k: getattr(existente, k) for k in (
                                 "titulo", "subtitulo", "autor", "espirito", "editora", "ano_publicacao",
                                 "paginas", "idioma", "categoria", "descricao", "capa_url")})
    return SugestaoLivro(**await consulta_isbn.consultar(isbn))


@router.get("/livros", response_model=list[LivroOut])
def pesquisar(
    q: str | None = Query(None, description="Título, autor, espírito, editora, ISBN..."),
    categoria: str | None = None,
    somente_com_estoque: bool = False,
    limite: int = Query(50, le=200),
    db: Session = Depends(get_db),
):
    stmt = select(Livro).where(Livro.ativo.is_(True)).options(selectinload(Livro.itens_estoque))
    if q:
        isbn = normalizar_isbn(q)
        if isbn:
            stmt = stmt.where(or_(Livro.isbn == isbn, Livro.codigo_interno == q.strip()))
        else:
            # Cada palavra precisa aparecer em algum campo (sem acento / maiúscula)
            for termo in normalizar(q).split():
                stmt = stmt.where(Livro.busca.like(f"%{termo}%"))
    if categoria:
        stmt = stmt.where(Livro.categoria == categoria)
    if somente_com_estoque:
        stmt = stmt.where(Livro.itens_estoque.any(ItemEstoque.quantidade > 0))
    return db.scalars(stmt.order_by(Livro.titulo).limit(limite)).all()


@router.get("/livros/categorias", response_model=list[str])
def categorias(db: Session = Depends(get_db)):
    return [c for c in db.scalars(select(Livro.categoria).distinct().order_by(Livro.categoria)) if c]


@router.get("/livros/{livro_id}", response_model=LivroOut)
def detalhar(livro_id: int, db: Session = Depends(get_db)):
    return _obter(db, livro_id)


@router.post("/livros", response_model=LivroOut, status_code=201)
def criar(dados: LivroCreate, db: Session = Depends(get_db), u: Usuario = Depends(usuario_atual)):
    campos = dados.model_dump(exclude={"estoque"})
    campos["isbn"] = _isbn_ou_erro(campos.get("isbn"))
    livro = Livro(**campos)
    livro.busca = texto_busca(livro)
    db.add(livro)
    condicoes = set()
    for e in dados.estoque:
        if e.condicao in condicoes:
            raise HTTPException(422, f"Condição {e.condicao} repetida")
        condicoes.add(e.condicao)
        item = ItemEstoque(livro=livro, quantidade=0,
                           **e.model_dump(exclude={"quantidade_inicial", "custo_unitario"}))
        db.add(item)
        if e.quantidade_inicial:
            registrar_entrada(db, item, e.quantidade_inicial, e.custo_unitario, "Estoque inicial", u.id)
        else:
            item.custo_unitario = e.custo_unitario
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Já existe livro com este ISBN ou código interno")
    return _obter(db, livro.id)


@router.put("/livros/{livro_id}", response_model=LivroOut)
def atualizar(livro_id: int, dados: LivroUpdate, db: Session = Depends(get_db)):
    livro = _obter(db, livro_id)
    campos = dados.model_dump(exclude_unset=True)
    if "isbn" in campos:
        campos["isbn"] = _isbn_ou_erro(campos["isbn"])
    for k, v in campos.items():
        setattr(livro, k, v)
    livro.busca = texto_busca(livro)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Já existe livro com este ISBN ou código interno")
    return _obter(db, livro_id)


@router.delete("/livros/{livro_id}", status_code=204, dependencies=[Depends(somente_admin)])
def inativar(livro_id: int, db: Session = Depends(get_db)):
    """Exclusão lógica: mantém o histórico de vendas. Somente administrador."""
    livro = _obter(db, livro_id)
    livro.ativo = False
    db.commit()


@router.post("/livros/{livro_id}/capa", response_model=LivroOut)
async def enviar_capa(livro_id: int, arquivo: UploadFile = File(...), db: Session = Depends(get_db)):
    """Recebe a foto do livro (ex.: tirada pelo celular), corrige rotação e reduz para 800px.
    O navegador já envia a foto reduzida (frontend/src/imagem.js); aqui é a garantia."""
    livro = _obter(db, livro_id)
    conteudo = await arquivo.read()
    if len(conteudo) > 15 * 1024 * 1024:
        raise HTTPException(413, "Imagem muito grande (máx. 15 MB)")
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(conteudo))).convert("RGB")
    except Exception:
        raise HTTPException(422, "Arquivo não é uma imagem válida")
    img.thumbnail((800, 800))
    destino = Path(settings.upload_dir)
    destino.mkdir(parents=True, exist_ok=True)
    nome = f"livro-{livro.id}-{uuid.uuid4().hex[:8]}.jpg"
    img.save(destino / nome, "JPEG", quality=82, optimize=True, progressive=True)  # sem EXIF/GPS
    if livro.capa_arquivo:
        (destino / livro.capa_arquivo).unlink(missing_ok=True)
    livro.capa_arquivo = nome
    db.commit()
    return _obter(db, livro_id)
