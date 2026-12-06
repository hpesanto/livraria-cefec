from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import ItemEstoque, ItemVenda, StatusVenda, TipoMovimento, Venda
from ..schemas import ItemVendaOut, VendaCreate, VendaOut
from ..services.estoque import registrar_movimento

router = APIRouter(prefix="/api/vendas", tags=["vendas"])
FUSO = ZoneInfo("America/Sao_Paulo")


def intervalo_utc(inicio: date | None, fim: date | None) -> tuple[datetime, datetime]:
    """Converte datas locais (Brasília) em intervalo UTC [inicio, fim+1d)."""
    hoje = datetime.now(FUSO).date()
    inicio = inicio or hoje
    fim = fim or hoje
    a = datetime.combine(inicio, time.min, FUSO).astimezone(timezone.utc)
    b = datetime.combine(fim + timedelta(days=1), time.min, FUSO).astimezone(timezone.utc)
    return a, b


def para_saida(v: Venda) -> VendaOut:
    out = VendaOut.model_validate(v)
    out.itens = [
        ItemVendaOut(**ItemVendaOut.model_validate(i).model_dump(exclude={"titulo", "condicao"}),
                     titulo=i.item.livro.titulo, condicao=i.item.condicao)
        for i in v.itens
    ]
    return out


def _carregar(db: Session, venda_id: int) -> Venda:
    v = db.get(Venda, venda_id, options=[selectinload(Venda.itens).selectinload(ItemVenda.item)
                                         .selectinload(ItemEstoque.livro)])
    if not v:
        raise HTTPException(404, "Venda não encontrada")
    return v


@router.post("", response_model=VendaOut, status_code=201)
def registrar_venda(dados: VendaCreate, db: Session = Depends(get_db)):
    """Registra a venda e dá baixa no estoque na mesma transação."""
    ids = sorted({i.item_estoque_id for i in dados.itens})
    # Trava as linhas de estoque (ordem fixa evita deadlock entre dois caixas)
    itens_estoque = {
        i.id: i for i in db.scalars(select(ItemEstoque).where(ItemEstoque.id.in_(ids))
                                    .order_by(ItemEstoque.id).with_for_update())
    }
    faltando = set(ids) - itens_estoque.keys()
    if faltando:
        raise HTTPException(404, f"Itens de estoque inexistentes: {sorted(faltando)}")

    pedido: dict[int, int] = {}
    for i in dados.itens:
        pedido[i.item_estoque_id] = pedido.get(i.item_estoque_id, 0) + i.quantidade
    for item_id, qtd in pedido.items():
        est = itens_estoque[item_id]
        if est.quantidade < qtd:
            raise HTTPException(409, f"Estoque insuficiente para '{est.livro.titulo}' "
                                     f"({est.condicao.value}): disponível {est.quantidade}, pedido {qtd}")

    venda = Venda(forma_pagamento=dados.forma_pagamento, desconto=dados.desconto,
                  vendedor=dados.vendedor, observacao=dados.observacao,
                  data=datetime.now(timezone.utc), subtotal=Decimal("0"), total=Decimal("0"))
    subtotal = Decimal("0")
    for i in dados.itens:
        est = itens_estoque[i.item_estoque_id]
        preco = i.preco_unitario if i.preco_unitario is not None else est.preco_venda
        venda.itens.append(ItemVenda(item=est, quantidade=i.quantidade, preco_unitario=preco,
                                     custo_unitario=est.custo_unitario))
        subtotal += preco * i.quantidade
    if dados.desconto > subtotal:
        raise HTTPException(422, "Desconto maior que o valor da venda")
    venda.subtotal = subtotal
    venda.total = subtotal - dados.desconto
    db.add(venda)
    db.flush()

    for i in venda.itens:
        registrar_movimento(db, i.item, TipoMovimento.VENDA, -i.quantidade, venda_id=venda.id)
    db.commit()
    return para_saida(_carregar(db, venda.id))


@router.get("", response_model=list[VendaOut])
def listar(inicio: date | None = None, fim: date | None = None, incluir_canceladas: bool = True,
           db: Session = Depends(get_db)):
    a, b = intervalo_utc(inicio, fim)
    stmt = (select(Venda).where(Venda.data >= a, Venda.data < b)
            .options(selectinload(Venda.itens).selectinload(ItemVenda.item).selectinload(ItemEstoque.livro))
            .order_by(Venda.data.desc()))
    if not incluir_canceladas:
        stmt = stmt.where(Venda.status == StatusVenda.CONCLUIDA)
    return [para_saida(v) for v in db.scalars(stmt)]


@router.get("/{venda_id}", response_model=VendaOut)
def detalhar(venda_id: int, db: Session = Depends(get_db)):
    return para_saida(_carregar(db, venda_id))


@router.post("/{venda_id}/cancelar", response_model=VendaOut)
def cancelar(venda_id: int, db: Session = Depends(get_db)):
    """Cancela a venda e devolve os livros ao estoque."""
    venda = _carregar(db, venda_id)
    if venda.status == StatusVenda.CANCELADA:
        raise HTTPException(409, "Venda já cancelada")
    for i in venda.itens:
        est = db.scalar(select(ItemEstoque).where(ItemEstoque.id == i.item_estoque_id).with_for_update())
        registrar_movimento(db, est, TipoMovimento.CANCELAMENTO_VENDA, i.quantidade, venda_id=venda.id)
    venda.status = StatusVenda.CANCELADA
    db.commit()
    return para_saida(_carregar(db, venda_id))
