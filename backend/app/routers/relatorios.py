"""Relatórios de vendas e de estoque (JSON para a tela, CSV para planilha)."""
import csv
import io
from collections import defaultdict
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import ItemEstoque, ItemVenda, Livro, StatusVenda, Venda
from .vendas import FUSO, intervalo_utc

router = APIRouter(prefix="/api/relatorios", tags=["relatórios"])
ZERO = Decimal("0")


def _csv(nome: str, cabecalho: list[str], linhas: list[list]) -> StreamingResponse:
    buf = io.StringIO()
    buf.write("﻿")  # BOM: Excel abre acentos corretamente
    w = csv.writer(buf, delimiter=";")
    w.writerow(cabecalho)
    for linha in linhas:
        w.writerow([str(c).replace(".", ",") if isinstance(c, Decimal) else c for c in linha])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{nome}"'})


@router.get("/vendas")
def relatorio_vendas(inicio: date | None = None, fim: date | None = None, formato: str = "json",
                     db: Session = Depends(get_db)):
    a, b = intervalo_utc(inicio, fim)
    vendas = db.scalars(
        select(Venda).where(Venda.data >= a, Venda.data < b, Venda.status == StatusVenda.CONCLUIDA)
        .options(selectinload(Venda.itens).selectinload(ItemVenda.item).selectinload(ItemEstoque.livro))
        .order_by(Venda.data)
    ).all()

    faturamento = sum((v.total for v in vendas), ZERO)
    descontos = sum((v.desconto for v in vendas), ZERO)
    custo = ZERO
    itens_sem_custo = 0
    qtd_livros = 0
    por_pagamento: dict[str, Decimal] = defaultdict(lambda: ZERO)
    por_dia: dict[str, dict] = defaultdict(lambda: {"vendas": 0, "livros": 0, "total": ZERO})
    por_condicao: dict[str, dict] = defaultdict(lambda: {"livros": 0, "total": ZERO})
    por_livro: dict[int, dict] = {}
    linhas_csv = []

    for v in vendas:
        dia = v.data.astimezone(FUSO).date().isoformat() if v.data.tzinfo else v.data.date().isoformat()
        por_pagamento[v.forma_pagamento.value] += v.total
        por_dia[dia]["vendas"] += 1
        por_dia[dia]["total"] += v.total
        for i in v.itens:
            qtd_livros += i.quantidade
            por_dia[dia]["livros"] += i.quantidade
            valor = i.preco_unitario * i.quantidade
            por_condicao[i.item.condicao.value]["livros"] += i.quantidade
            por_condicao[i.item.condicao.value]["total"] += valor
            if i.custo_unitario is not None:
                custo += i.custo_unitario * i.quantidade
            else:
                itens_sem_custo += i.quantidade
            livro = i.item.livro
            p = por_livro.setdefault(livro.id, {"livro_id": livro.id, "titulo": livro.titulo,
                                                 "autor": livro.autor, "quantidade": 0, "total": ZERO})
            p["quantidade"] += i.quantidade
            p["total"] += valor
            linhas_csv.append([v.id, dia, v.forma_pagamento.value, livro.titulo, livro.isbn or "",
                               i.item.condicao.value, i.quantidade, i.preco_unitario, valor,
                               i.custo_unitario if i.custo_unitario is not None else ""])

    if formato == "csv":
        return _csv(f"vendas_{a.date()}_{b.date()}.csv",
                    ["venda", "data", "pagamento", "titulo", "isbn", "condicao", "qtd",
                     "preco_unit", "valor", "custo_unit"], linhas_csv)

    margem = faturamento - custo
    return {
        "periodo": {"inicio": str(inicio or date.today()), "fim": str(fim or date.today())},
        "resumo": {
            "quantidade_vendas": len(vendas),
            "livros_vendidos": qtd_livros,
            "faturamento": faturamento,
            "descontos": descontos,
            "custo_mercadoria": custo,
            "margem_bruta": margem,
            "margem_percentual": round(float(margem / faturamento * 100), 1) if faturamento else 0,
            "ticket_medio": (faturamento / len(vendas)).quantize(Decimal("0.01")) if vendas else ZERO,
            "livros_sem_custo": itens_sem_custo,  # usados/doados: margem = 100%
        },
        "por_forma_pagamento": [{"forma": k, "total": t} for k, t in sorted(por_pagamento.items())],
        "por_condicao": [{"condicao": k, **d} for k, d in sorted(por_condicao.items())],
        "por_dia": [{"dia": k, **d} for k, d in sorted(por_dia.items())],
        "mais_vendidos": sorted(por_livro.values(), key=lambda x: (-x["quantidade"], x["titulo"]))[:20],
    }


@router.get("/estoque")
def relatorio_estoque(formato: str = "json", db: Session = Depends(get_db)):
    itens = db.scalars(
        select(ItemEstoque).join(Livro).where(Livro.ativo.is_(True))
        .options(selectinload(ItemEstoque.livro)).order_by(Livro.titulo, ItemEstoque.condicao)
    ).all()
    linhas = []
    tot = {"titulos": len({i.livro_id for i in itens}), "exemplares": 0, "valor_custo": ZERO,
           "valor_venda": ZERO, "itens_abaixo_minimo": 0, "itens_zerados": 0}
    for i in itens:
        vc = (i.custo_unitario or ZERO) * i.quantidade
        vv = i.preco_venda * i.quantidade
        tot["exemplares"] += i.quantidade
        tot["valor_custo"] += vc
        tot["valor_venda"] += vv
        tot["itens_abaixo_minimo"] += int(i.quantidade <= i.estoque_minimo)
        tot["itens_zerados"] += int(i.quantidade == 0)
        linhas.append({
            "item_estoque_id": i.id, "titulo": i.livro.titulo, "autor": i.livro.autor,
            "espirito": i.livro.espirito, "isbn": i.livro.isbn, "condicao": i.condicao.value,
            "quantidade": i.quantidade, "estoque_minimo": i.estoque_minimo,
            "preco_venda": i.preco_venda, "custo_unitario": i.custo_unitario,
            "valor_custo": vc, "valor_venda": vv, "localizacao": i.localizacao,
            "abaixo_minimo": i.quantidade <= i.estoque_minimo,
        })
    if formato == "csv":
        cab = ["titulo", "autor", "espirito", "isbn", "condicao", "quantidade", "estoque_minimo",
               "preco_venda", "custo_unitario", "valor_custo", "valor_venda", "localizacao"]
        return _csv("estoque.csv", cab, [[l[c] if l[c] is not None else "" for c in cab] for l in linhas])
    return {"totais": tot, "itens": linhas}
