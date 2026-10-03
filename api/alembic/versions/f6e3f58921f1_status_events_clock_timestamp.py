"""Time status events by when they're written

now() is when the transaction began, so a change that waited for another's
row lock could be stamped before it. clock_timestamp() is the insert time.

Revision ID: f6e3f58921f1
Revises: 3db9d3908085
Create Date: 2026-10-03 13:08:52.114306

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f6e3f58921f1"
down_revision: str | Sequence[str] | None = "3db9d3908085"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "status_events", "changed_at", server_default=sa.text("clock_timestamp()")
    )


def downgrade() -> None:
    op.alter_column("status_events", "changed_at", server_default=sa.text("now()"))
