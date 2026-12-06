from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ItemEstoque, Livro, MovimentoEstoque, TipoMovimento, Usuario
from ..seguranca import usuario_atual
from ..schemas import (
    AjusteEstoque,
    EntradaEstoque,
    ItemEstoqueCreate,
    ItemEstoqueOut,
    ItemEstoqueUpdate,
    MovimentoOut,
)
from ..services.estoque import registrar_entrada, registrar_movimento

router = APIRouter(prefix="/api/estoque", tags=["estoque"])


class ItemEstoqueDetalhe(ItemEstoqueOut):
    titulo: str
    autor: str | None
    espirito: str | None
    isbn: str | None
    abaixo_minimo: bool


def _item(db: Session, item_id: int, travar: bool = False) -> ItemEstoque:
    stmt = select(ItemEstoque).where(ItemEstoque.id == item_id)
    if travar:
        stmt = stmt.with_for_update()
    item = db.scalar(stmt)
    if not item:
        raise HTTPException(404, "Item de estoque não encontrado")
    return item


def _detalhe(i: ItemEstoque) -> ItemEstoqueDetalhe:
    return ItemEstoqueDetalhe(
        **ItemEstoqueOut.model_validate(i).model_dump(),
        titulo=i.livro.titulo, autor=i.livro.autor, espirito=i.livro.espirito, isbn=i.livro.isbn,
        abaixo_minimo=i.quantidade <= i.estoque_minimo,
    )


@router.get("", response_model=list[ItemEstoqueDetalhe])
def listar(somente_abaixo_minimo: bool = False, db: Session = Depends(get_db)):
    itens = db.scalars(
        select(ItemEstoque).join(Livro).where(Livro.ativo.is_(True)).order_by(Livro.titulo, ItemEstoque.condicao)
    ).all()
    res = [_detalhe(i) for i in itens]
    return [r for r in res if r.abaixo_minimo] if somente_abaixo_minimo else res


class NovoItem(ItemEstoqueCreate):
    livro_id: int


@router.post("", response_model=ItemEstoqueOut, status_code=201)
def criar_item(dados: NovoItem, db: Session = Depends(get_db), u: Usuario = Depends(usuario_atual)):
    if not db.get(Livro, dados.livro_id):
        raise HTTPException(404, "Livro não encontrado")
    item = ItemEstoque(quantidade=0, **dados.model_dump(exclude={"quantidade_inicial", "custo_unitario"}))
    db.add(item)
    if dados.quantidade_inicial:
        registrar_entrada(db, item, dados.quantidade_inicial, dados.custo_unitario, "Estoque inicial", u.id)
    else:
        item.custo_unitario = dados.custo_unitario
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Este livro já tem estoque cadastrado nesta condição")
    return item


@router.put("/{item_id}", response_model=ItemEstoqueOut)
def atualizar_item(item_id: int, dados: ItemEstoqueUpdate, db: Session = Depends(get_db)):
    item = _item(db, item_id)
    for k, v in dados.model_dump(exclude_unset=True).items():
        setattr(item, k, v)
    db.commit()
    return item


@router.post("/{item_id}/entrada", response_model=ItemEstoqueOut)
def entrada(item_id: int, dados: EntradaEstoque, db: Session = Depends(get_db),
            u: Usuario = Depends(usuario_atual)):
    """Compra de livros novos (com custo) ou recebimento de usados/doações."""
    item = _item(db, item_id, travar=True)
    registrar_entrada(db, item, dados.quantidade, dados.custo_unitario, dados.observacao, u.id)
    db.commit()
    return item


@router.post("/{item_id}/ajuste", response_model=ItemEstoqueOut)
def ajuste(item_id: int, dados: AjusteEstoque, db: Session = Depends(get_db),
           u: Usuario = Depends(usuario_atual)):
    """Inventário: informa a quantidade contada; a diferença vira um movimento de AJUSTE."""
    item = _item(db, item_id, travar=True)
    diferenca = dados.quantidade_contada - item.quantidade
    if diferenca:
        registrar_movimento(db, item, TipoMovimento.AJUSTE, diferenca,
                            observacao=dados.observacao or "Ajuste de inventário", usuario_id=u.id)
        db.commit()
    return item


@router.get("/{item_id}/movimentos", response_model=list[MovimentoOut])
def movimentos(item_id: int, db: Session = Depends(get_db)):
    _item(db, item_id)
    return db.scalars(
        select(MovimentoEstoque).where(MovimentoEstoque.item_estoque_id == item_id)
        .order_by(MovimentoEstoque.criado_em.desc(), MovimentoEstoque.id.desc())
    ).all()
