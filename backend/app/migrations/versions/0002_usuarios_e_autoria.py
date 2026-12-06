"""Usuários (login/perfis) e autoria de vendas e movimentos de estoque

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-06 10:53:57.665872
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0002'
down_revision: str | None = '0001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('usuarios',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('login', sa.String(length=50), nullable=False),
    sa.Column('nome', sa.String(length=100), nullable=False),
    sa.Column('senha_hash', sa.String(length=100), nullable=False),
    sa.Column('perfil', sa.Enum('ADMIN', 'OPERADOR', name='perfil'), nullable=False),
    sa.Column('ativo', sa.Boolean(), nullable=False),
    sa.Column('deve_trocar_senha', sa.Boolean(), nullable=False),
    sa.Column('versao_sessao', sa.Integer(), nullable=False),
    sa.Column('ultimo_acesso', sa.DateTime(timezone=True), nullable=True),
    sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_usuarios_login'), ['login'], unique=True)

    with op.batch_alter_table('movimentos_estoque', schema=None) as batch_op:
        batch_op.add_column(sa.Column('usuario_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_movimentos_estoque_usuario', 'usuarios', ['usuario_id'], ['id'])

    with op.batch_alter_table('vendas', schema=None) as batch_op:
        batch_op.add_column(sa.Column('usuario_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('cancelada_por_id', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_vendas_usuario_id'), ['usuario_id'], unique=False)
        batch_op.create_foreign_key('fk_vendas_cancelada_por', 'usuarios', ['cancelada_por_id'], ['id'])
        batch_op.create_foreign_key('fk_vendas_usuario', 'usuarios', ['usuario_id'], ['id'])


def downgrade() -> None:
    with op.batch_alter_table('vendas', schema=None) as batch_op:
        batch_op.drop_constraint('fk_vendas_usuario', type_='foreignkey')
        batch_op.drop_constraint('fk_vendas_cancelada_por', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_vendas_usuario_id'))
        batch_op.drop_column('cancelada_por_id')
        batch_op.drop_column('usuario_id')

    with op.batch_alter_table('movimentos_estoque', schema=None) as batch_op:
        batch_op.drop_constraint('fk_movimentos_estoque_usuario', type_='foreignkey')
        batch_op.drop_column('usuario_id')

    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_usuarios_login'))

    op.drop_table('usuarios')
    sa.Enum(name='perfil').drop(op.get_bind(), checkfirst=True)
