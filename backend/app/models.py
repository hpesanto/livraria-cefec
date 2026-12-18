"""Modelo de dados da Livraria Leopoldo Machado (CEFEC).

Livro          -> a obra (catálogo): ISBN, título, autor/médium, espírito, editora...
ItemEstoque    -> a obra numa condição (NOVO ou USADO), com preço, custo e quantidade
MovimentoEstoque -> histórico de toda entrada/saída (auditoria do estoque)
Venda / ItemVenda -> a venda e seus itens (preço e custo congelados no momento da venda)
Usuario        -> quem acessa o sistema (ADMIN ou OPERADOR)
"""
import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

Dinheiro = Numeric(10, 2)


class Condicao(str, enum.Enum):
    NOVO = "NOVO"
    USADO = "USADO"


class TipoMovimento(str, enum.Enum):
    ENTRADA = "ENTRADA"            # compra de livros novos / doação de usados
    VENDA = "VENDA"
    CANCELAMENTO_VENDA = "CANCELAMENTO_VENDA"
    AJUSTE = "AJUSTE"              # inventário, perda, avaria


class FormaPagamento(str, enum.Enum):
    DINHEIRO = "DINHEIRO"
    PIX = "PIX"
    DEBITO = "DEBITO"
    CREDITO = "CREDITO"
    OUTRO = "OUTRO"


class StatusVenda(str, enum.Enum):
    CONCLUIDA = "CONCLUIDA"
    CANCELADA = "CANCELADA"


class Perfil(str, enum.Enum):
    ADMIN = "ADMIN"          # tudo, inclusive relatórios e cadastro de usuários
    OPERADOR = "OPERADOR"    # balcão: livros, preços, estoque e vendas (sem relatórios)


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(String(50), unique=True, index=True)  # sempre minúsculo
    nome: Mapped[str] = mapped_column(String(100))
    senha_hash: Mapped[str] = mapped_column(String(100))
    perfil: Mapped[Perfil] = mapped_column(Enum(Perfil, name="perfil"), default=Perfil.OPERADOR)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    deve_trocar_senha: Mapped[bool] = mapped_column(Boolean, default=True)
    # Incrementado ao trocar senha/desativar: invalida sessões abertas em outros aparelhos
    versao_sessao: Mapped[int] = mapped_column(Integer, default=0)
    ultimo_acesso: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Mensagem(Base):
    """Mensagem de acolhida exibida na tela de login (editável pelo administrador)."""
    __tablename__ = "mensagens"

    id: Mapped[int] = mapped_column(primary_key=True)
    texto: Mapped[str] = mapped_column(String(400))
    autor: Mapped[str | None] = mapped_column(String(150))   # ex.: Allan Kardec, Emmanuel
    fonte: Mapped[str | None] = mapped_column(String(200))   # ex.: O Evangelho segundo o Espiritismo, cap. XV
    ativa: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Livro(Base):
    __tablename__ = "livros"

    id: Mapped[int] = mapped_column(primary_key=True)
    isbn: Mapped[str | None] = mapped_column(String(13), unique=True, index=True)
    codigo_interno: Mapped[str | None] = mapped_column(String(30), unique=True, index=True)
    titulo: Mapped[str] = mapped_column(String(300))
    subtitulo: Mapped[str | None] = mapped_column(String(300))
    autor: Mapped[str | None] = mapped_column(String(300))        # autor encarnado / médium
    espirito: Mapped[str | None] = mapped_column(String(200))     # autor espiritual
    editora: Mapped[str | None] = mapped_column(String(200))
    ano_publicacao: Mapped[int | None] = mapped_column(Integer)
    edicao: Mapped[str | None] = mapped_column(String(50))
    paginas: Mapped[int | None] = mapped_column(Integer)
    idioma: Mapped[str | None] = mapped_column(String(20))
    categoria: Mapped[str | None] = mapped_column(String(100))
    colecao: Mapped[str | None] = mapped_column(String(200))      # série (ex.: "A Vida no Mundo Espiritual")
    descricao: Mapped[str | None] = mapped_column(Text)
    capa_url: Mapped[str | None] = mapped_column(String(500))     # capa sugerida pela internet
    capa_arquivo: Mapped[str | None] = mapped_column(String(200)) # foto enviada pelo usuário
    busca: Mapped[str] = mapped_column(Text, default="", index=False)  # texto normalizado p/ pesquisa
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    itens_estoque: Mapped[list["ItemEstoque"]] = relationship(
        back_populates="livro", cascade="all, delete-orphan", order_by="ItemEstoque.condicao"
    )


class ItemEstoque(Base):
    __tablename__ = "itens_estoque"
    __table_args__ = (UniqueConstraint("livro_id", "condicao", name="uq_livro_condicao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    livro_id: Mapped[int] = mapped_column(ForeignKey("livros.id", ondelete="CASCADE"), index=True)
    condicao: Mapped[Condicao] = mapped_column(Enum(Condicao, name="condicao"))
    preco_venda: Mapped[Decimal] = mapped_column(Dinheiro, default=Decimal("0"))
    custo_unitario: Mapped[Decimal | None] = mapped_column(Dinheiro)  # custo médio (livros novos)
    quantidade: Mapped[int] = mapped_column(Integer, default=0)
    estoque_minimo: Mapped[int] = mapped_column(Integer, default=0)
    localizacao: Mapped[str | None] = mapped_column(String(100))      # estante/prateleira

    livro: Mapped[Livro] = relationship(back_populates="itens_estoque")


class MovimentoEstoque(Base):
    __tablename__ = "movimentos_estoque"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_estoque_id: Mapped[int] = mapped_column(ForeignKey("itens_estoque.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[TipoMovimento] = mapped_column(Enum(TipoMovimento, name="tipo_movimento"))
    quantidade: Mapped[int] = mapped_column(Integer)  # positivo = entrada, negativo = saída
    custo_unitario: Mapped[Decimal | None] = mapped_column(Dinheiro)
    venda_id: Mapped[int | None] = mapped_column(ForeignKey("vendas.id"))
    observacao: Mapped[str | None] = mapped_column(String(300))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    item: Mapped[ItemEstoque] = relationship()


class Venda(Base):
    __tablename__ = "vendas"

    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    forma_pagamento: Mapped[FormaPagamento] = mapped_column(Enum(FormaPagamento, name="forma_pagamento"))
    subtotal: Mapped[Decimal] = mapped_column(Dinheiro)
    desconto: Mapped[Decimal] = mapped_column(Dinheiro, default=Decimal("0"))
    total: Mapped[Decimal] = mapped_column(Dinheiro)
    status: Mapped[StatusVenda] = mapped_column(
        Enum(StatusVenda, name="status_venda"), default=StatusVenda.CONCLUIDA
    )
    vendedor: Mapped[str | None] = mapped_column(String(100))   # nome de quem vendeu (snapshot)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    cancelada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    observacao: Mapped[str | None] = mapped_column(String(300))

    itens: Mapped[list["ItemVenda"]] = relationship(back_populates="venda", cascade="all, delete-orphan")


class ItemVenda(Base):
    __tablename__ = "itens_venda"

    id: Mapped[int] = mapped_column(primary_key=True)
    venda_id: Mapped[int] = mapped_column(ForeignKey("vendas.id", ondelete="CASCADE"), index=True)
    item_estoque_id: Mapped[int] = mapped_column(ForeignKey("itens_estoque.id"))
    quantidade: Mapped[int] = mapped_column(Integer)
    preco_unitario: Mapped[Decimal] = mapped_column(Dinheiro)
    custo_unitario: Mapped[Decimal | None] = mapped_column(Dinheiro)  # snapshot p/ cálculo de margem

    venda: Mapped[Venda] = relationship(back_populates="itens")
    item: Mapped[ItemEstoque] = relationship()
