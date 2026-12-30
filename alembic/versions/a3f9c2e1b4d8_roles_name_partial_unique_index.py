"""replace roles name unique with active partial unique index

Revision ID: a3f9c2e1b4d8
Revises: d8a75e1e1de9
Create Date: 2026-12-30 20:53:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a3f9c2e1b4d8"
down_revision: str | None = "d8a75e1e1de9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index("ix_roles_name", table_name="roles")
    op.create_index("ix_roles_name", "roles", ["name"], unique=False)
    op.create_index(
        "uq_roles_name_active",
        "roles",
        ["name"],
        unique=True,
        postgresql_where=sa.text("delete_flag IS FALSE"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_roles_name_active",
        table_name="roles",
        postgresql_where=sa.text("delete_flag IS FALSE"),
    )
    op.drop_index("ix_roles_name", table_name="roles")
    op.create_index("ix_roles_name", "roles", ["name"], unique=True)
