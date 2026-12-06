from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from ..models import ItemEstoque, MovimentoEstoque, TipoMovimento


def registrar_entrada(db: Session, item: ItemEstoque, quantidade: int,
                      custo_unitario: Decimal | None, observacao: str | None = None,
                      usuario_id: int | None = None) -> MovimentoEstoque:
    """Entrada de livros. Se houver custo, recalcula o custo médio ponderado."""
    if custo_unitario is not None:
        qtd_atual = max(item.quantidade, 0)
        custo_atual = item.custo_unitario if item.custo_unitario is not None else custo_unitario
        novo = (custo_atual * qtd_atual + custo_unitario * quantidade) / (qtd_atual + quantidade)
        item.custo_unitario = novo.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    item.quantidade += quantidade
    mov = MovimentoEstoque(item=item, tipo=TipoMovimento.ENTRADA, quantidade=quantidade,
                           custo_unitario=custo_unitario, observacao=observacao, usuario_id=usuario_id)
    db.add(mov)
    return mov


def registrar_movimento(db: Session, item: ItemEstoque, tipo: TipoMovimento, quantidade: int,
                        venda_id: int | None = None, observacao: str | None = None,
                        usuario_id: int | None = None) -> MovimentoEstoque:
    """Movimento genérico (quantidade com sinal: negativo = saída)."""
    item.quantidade += quantidade
    mov = MovimentoEstoque(item=item, tipo=tipo, quantidade=quantidade, venda_id=venda_id,
                           custo_unitario=item.custo_unitario, observacao=observacao,
                           usuario_id=usuario_id)
    db.add(mov)
    return mov
