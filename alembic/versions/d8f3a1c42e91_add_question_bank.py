"""add question bank

Revision ID: d8f3a1c42e91
Revises: c4706f85df63
Create Date: 2026-12-07 20:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd8f3a1c42e91'
down_revision: Union[str, Sequence[str], None] = 'c4706f85df63'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'question_bank',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('category', sa.String(length=64), nullable=False),
        sa.Column('skill_name', sa.String(length=80), nullable=True),
        sa.Column('difficulty', sa.String(length=24), nullable=False, server_default='intermediate'),
        sa.Column('question_text', sa.String(length=500), nullable=False),
        sa.Column('options', sa.JSON(), nullable=False),
        sa.Column('correct_index', sa.Integer(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category', 'skill_name', 'question_text', name='uq_question_bank_entry'),
    )
    op.create_index('ix_question_bank_category', 'question_bank', ['category'])
    op.create_index('ix_question_bank_skill_name', 'question_bank', ['skill_name'])


def downgrade() -> None:
    op.drop_index('ix_question_bank_skill_name', table_name='question_bank')
    op.drop_index('ix_question_bank_category', table_name='question_bank')
    op.drop_table('question_bank')
