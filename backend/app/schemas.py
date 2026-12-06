from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from .models import Condicao, FormaPagamento, StatusVenda, TipoMovimento


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Estoque ----------
class ItemEstoqueBase(BaseModel):
    condicao: Condicao
    preco_venda: Decimal = Field(ge=0)
    custo_unitario: Decimal | None = Field(default=None, ge=0)
    estoque_minimo: int = Field(default=0, ge=0)
    localizacao: str | None = None


class ItemEstoqueCreate(ItemEstoqueBase):
    quantidade_inicial: int = Field(default=0, ge=0)


class ItemEstoqueUpdate(BaseModel):
    preco_venda: Decimal | None = Field(default=None, ge=0)
    custo_unitario: Decimal | None = Field(default=None, ge=0)
    estoque_minimo: int | None = Field(default=None, ge=0)
    localizacao: str | None = None


class ItemEstoqueOut(ORM):
    id: int
    livro_id: int
    condicao: Condicao
    preco_venda: Decimal
    custo_unitario: Decimal | None
    quantidade: int
    estoque_minimo: int
    localizacao: str | None


class EntradaEstoque(BaseModel):
    quantidade: int = Field(gt=0)
    custo_unitario: Decimal | None = Field(default=None, ge=0)
    observacao: str | None = None


class AjusteEstoque(BaseModel):
    quantidade_contada: int = Field(ge=0, description="Quantidade real encontrada na prateleira")
    observacao: str | None = None


class MovimentoOut(ORM):
    id: int
    item_estoque_id: int
    tipo: TipoMovimento
    quantidade: int
    custo_unitario: Decimal | None
    venda_id: int | None
    observacao: str | None
    criado_em: datetime


# ---------- Livros ----------
class LivroBase(BaseModel):
    isbn: str | None = None
    codigo_interno: str | None = None
    titulo: str = Field(min_length=1, max_length=300)
    subtitulo: str | None = None
    autor: str | None = None
    espirito: str | None = None
    editora: str | None = None
    ano_publicacao: int | None = None
    edicao: str | None = None
    paginas: int | None = None
    idioma: str | None = None
    categoria: str | None = None
    colecao: str | None = None
    descricao: str | None = None
    capa_url: str | None = None


class LivroCreate(LivroBase):
    estoque: list[ItemEstoqueCreate] = []


class LivroUpdate(LivroBase):
    titulo: str | None = None  # type: ignore[assignment]


class LivroOut(LivroBase, ORM):
    id: int
    capa_arquivo: str | None
    ativo: bool
    itens_estoque: list[ItemEstoqueOut] = []


# ---------- ISBN ----------
class SugestaoLivro(BaseModel):
    isbn: str
    encontrado: bool
    fontes: list[str] = []
    titulo: str | None = None
    subtitulo: str | None = None
    autor: str | None = None
    espirito: str | None = None
    editora: str | None = None
    ano_publicacao: int | None = None
    paginas: int | None = None
    idioma: str | None = None
    categoria: str | None = None
    descricao: str | None = None
    capa_url: str | None = None
    livro_existente_id: int | None = None


# ---------- Vendas ----------
class ItemVendaIn(BaseModel):
    item_estoque_id: int
    quantidade: int = Field(gt=0)
    preco_unitario: Decimal | None = Field(default=None, ge=0, description="Se omitido, usa o preço de venda")


class VendaCreate(BaseModel):
    itens: list[ItemVendaIn] = Field(min_length=1)
    forma_pagamento: FormaPagamento
    desconto: Decimal = Field(default=Decimal("0"), ge=0)
    vendedor: str | None = None
    observacao: str | None = None


class ItemVendaOut(ORM):
    id: int
    item_estoque_id: int
    quantidade: int
    preco_unitario: Decimal
    custo_unitario: Decimal | None
    titulo: str | None = None
    condicao: Condicao | None = None


class VendaOut(ORM):
    id: int
    data: datetime
    forma_pagamento: FormaPagamento
    subtotal: Decimal
    desconto: Decimal
    total: Decimal
    status: StatusVenda
    vendedor: str | None
    observacao: str | None
    itens: list[ItemVendaOut] = []
