"""HNSW index on resume chunk embeddings

Revision ID: cc1c29b95c7c
Revises: f6e3f58921f1
Create Date: 2026-10-04 17:59:17.402518

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "cc1c29b95c7c"
down_revision: str | Sequence[str] | None = "f6e3f58921f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_resume_chunks_embedding",
        "resume_chunks",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


def downgrade() -> None:
    op.drop_index("ix_resume_chunks_embedding", table_name="resume_chunks")
