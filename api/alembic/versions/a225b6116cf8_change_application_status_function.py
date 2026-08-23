"""Change an application's status in one database function

The status column and the status_events row that records the change are
written by change_application_status(), so they can't drift apart: the
function runs inside the caller's transaction, and a failure in either write
rolls back both. It locks the row first, so two changes at once form one chain.

Revision ID: a225b6116cf8
Revises: 7a41c2e9d0b3
Create Date: 2026-08-23 10:12:37.402115

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a225b6116cf8"
down_revision: str | Sequence[str] | None = "7a41c2e9d0b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CREATE_FUNCTION = """
CREATE FUNCTION change_application_status(
    p_user_id uuid,
    p_application_id uuid,
    p_status application_status
) RETURNS applications
LANGUAGE plpgsql
AS $$
DECLARE
    app applications;
BEGIN
    -- Locked until the transaction ends, so a concurrent change waits here
    -- and then sees the status this one wrote.
    SELECT * INTO app
    FROM applications
    WHERE id = p_application_id AND user_id = p_user_id
    FOR UPDATE;

    -- Another user's application is NULL, as if it didn't exist.
    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    IF app.status IS DISTINCT FROM p_status THEN
        INSERT INTO status_events (id, application_id, from_status, to_status)
        VALUES (gen_random_uuid(), app.id, app.status, p_status);

        UPDATE applications
        SET status = p_status, updated_at = now()
        WHERE id = app.id
        RETURNING * INTO app;
    END IF;

    RETURN app;
END;
$$;
"""


def upgrade() -> None:
    op.execute(CREATE_FUNCTION)


def downgrade() -> None:
    op.execute(
        "DROP FUNCTION change_application_status(uuid, uuid, application_status)"
    )
