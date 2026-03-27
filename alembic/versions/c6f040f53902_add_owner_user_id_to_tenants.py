
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "c6f040f53902"
down_revision = "ba8dbe47652b"
branch_labels = None
depends_on = None


def upgrade():
    # -------------------------------
    # tenants table
    # -------------------------------
    op.add_column(
        "tenants",
        sa.Column(
            "owner_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,   # IMPORTANT: allow existing rows
        ),
    )

    op.add_column(
        "tenants",
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
    )

    op.create_index(
        "ix_tenants_owner_user_id",
        "tenants",
        ["owner_user_id"],
    )

    op.create_index(
        "ix_tenants_status",
        "tenants",
        ["status"],
    )

    op.create_unique_constraint(
        "uq_tenants_slug",
        "tenants",
        ["slug"],
    )


def downgrade():
    op.drop_constraint("uq_tenants_slug", "tenants", type_="unique")
    op.drop_index("ix_tenants_status", table_name="tenants")
    op.drop_index("ix_tenants_owner_user_id", table_name="tenants")
    op.drop_column("tenants", "status")
    op.drop_column("tenants", "owner_user_id")
