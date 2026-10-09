"""Input hash on fit analyses, to cache results

Revision ID: 7a41c2e9d0b3
Revises: cc1c29b95c7c
Create Date: 2026-10-09 16:32:18.204913

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7a41c2e9d0b3"
down_revision: str | Sequence[str] | None = "cc1c29b95c7c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "fit_analyses", sa.Column("input_hash", sa.String(length=64), nullable=True)
    )
    op.create_index(op.f("ix_fit_analyses_input_hash"), "fit_analyses", ["input_hash"])


def downgrade() -> None:
    op.drop_index(op.f("ix_fit_analyses_input_hash"), table_name="fit_analyses")
    op.drop_column("fit_analyses", "input_hash")
