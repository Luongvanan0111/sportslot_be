"""update terms drop version and add is_active

Revision ID: b7e4d1c9f2a6
Revises: a3f9c2e1b4d8
Create Date: 2026-12-31 15:50:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7e4d1c9f2a6"
down_revision: str | None = "a3f9c2e1b4d8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Remove legacy version index and column
    op.drop_index("ix_terms_version", table_name="terms")
    op.drop_column("terms", "version")

    # 2. Add boolean is_active column defaulting to false
    op.add_column(
        "terms",
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )

    # 3. Backfill at most one non-deleted active term based on effective_at
    op.execute(
        sa.text(
            """
            UPDATE terms
            SET is_active = TRUE
            WHERE id = (
                SELECT id
                FROM terms
                WHERE delete_flag IS FALSE AND effective_at <= NOW()
                ORDER BY effective_at DESC, id DESC
                LIMIT 1
            )
            """
        )
    )

    # 4. Create normal index and single-active partial unique index
    op.create_index("ix_terms_is_active", "terms", ["is_active"], unique=False)
    op.create_index(
        "uq_terms_single_active",
        "terms",
        ["is_active"],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE AND delete_flag IS FALSE"),
    )


def downgrade() -> None:
    # Reverse order of upgrade()
    op.drop_index("uq_terms_single_active", table_name="terms")
    op.drop_index("ix_terms_is_active", table_name="terms")
    op.drop_column("terms", "is_active")

    op.add_column(
        "terms",
        sa.Column("version", sa.Text(), server_default="", nullable=False),
    )
    op.alter_column("terms", "version", server_default=None)
    op.create_index("ix_terms_version", "terms", ["version"], unique=False)
