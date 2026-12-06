"""Mensagens de acolhida da tela de login (editáveis pelo administrador)

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-06 13:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0003'
down_revision: str | None = '0002'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Máximas da Codificação Espírita (domínio público) que já apareciam no login
INICIAIS = [
    ("Fora da caridade não há salvação.", "Allan Kardec",
     "O Evangelho segundo o Espiritismo, cap. XV"),
    ("Nascer, morrer, renascer ainda e progredir sem cessar, tal é a lei.", "Allan Kardec",
     "Inscrição no túmulo de Allan Kardec, Père-Lachaise, Paris"),
    ("Espíritas! amai-vos, este o primeiro ensinamento; instruí-vos, este o segundo.", "O Espírito de Verdade",
     "O Evangelho segundo o Espiritismo, cap. VI"),
    ("Reconhece-se o verdadeiro espírita pela sua transformação moral e pelos esforços que emprega "
     "para domar suas más inclinações.", "Allan Kardec",
     "O Evangelho segundo o Espiritismo, cap. XVII"),
]


def upgrade() -> None:
    mensagens = op.create_table('mensagens',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('texto', sa.String(length=400), nullable=False),
    sa.Column('autor', sa.String(length=150), nullable=True),
    sa.Column('fonte', sa.String(length=200), nullable=True),
    sa.Column('ativa', sa.Boolean(), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.bulk_insert(mensagens, [{"texto": t, "autor": a, "fonte": f, "ativa": True} for t, a, f in INICIAIS])


def downgrade() -> None:
    op.drop_table('mensagens')
