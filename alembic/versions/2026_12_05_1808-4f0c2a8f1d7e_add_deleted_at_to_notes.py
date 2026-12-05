"""add deleted_at to notes

Revision ID: 4f0c2a8f1d7e
Revises: bc8511c07b3f
Create Date: 2026-12-05 18:08:32
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4f0c2a8f1d7e"
down_revision: Union[str, Sequence[str], None] = "bc8511c07b3f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("notes", sa.Column("deleted_at", sa.DateTime(), nullable=True))
    op.create_index(op.f("ix_notes_deleted_at"), "notes", ["deleted_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_notes_deleted_at"), table_name="notes")
    op.drop_column("notes", "deleted_at")
