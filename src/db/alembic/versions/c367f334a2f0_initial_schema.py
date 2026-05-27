"""initial_schema

Revision ID: c367f334a2f0
Revises: 
Create Date: 2026-05-25 14:20:33.464289
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'c367f334a2f0'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('ofertas', schema=None) as batch_op:
        batch_op.alter_column('status_ciclo', existing_type=sa.NUMERIC(), type_=sa.String(), existing_nullable=True)
        batch_op.alter_column('ticker', existing_type=sa.NUMERIC(), type_=sa.String(), existing_nullable=True)
        batch_op.alter_column('segmento_fii', existing_type=sa.NUMERIC(), type_=sa.String(), existing_nullable=True)
        batch_op.alter_column('gestor', existing_type=sa.NUMERIC(), type_=sa.String(), existing_nullable=True)
        batch_op.alter_column('administrador', existing_type=sa.NUMERIC(), type_=sa.String(), existing_nullable=True)
        batch_op.create_index('ix_ofertas_status_ciclo', ['status_ciclo'], unique=False)
        batch_op.create_index('ix_ofertas_ticker', ['ticker'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('ofertas', schema=None) as batch_op:
        batch_op.drop_index('ix_ofertas_ticker')
        batch_op.drop_index('ix_ofertas_status_ciclo')
        batch_op.alter_column('administrador', existing_type=sa.String(), type_=sa.NUMERIC(), existing_nullable=True)
        batch_op.alter_column('gestor', existing_type=sa.String(), type_=sa.NUMERIC(), existing_nullable=True)
        batch_op.alter_column('segmento_fii', existing_type=sa.String(), type_=sa.NUMERIC(), existing_nullable=True)
        batch_op.alter_column('ticker', existing_type=sa.String(), type_=sa.NUMERIC(), existing_nullable=True)
        batch_op.alter_column('status_ciclo', existing_type=sa.String(), type_=sa.NUMERIC(), existing_nullable=True)
