"""safety plans (spec 013)

Revision ID: 9d3f6b1e2a47
Revises: 5e7a2c9d1f40
Create Date: 2026-12-06 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "9d3f6b1e2a47"
down_revision: str | Sequence[str] | None = "5e7a2c9d1f40"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "lumen_app"
# Written out rather than imported: a migration mustn't change when the code does.
KEYS = (
    "'warning_signs', 'coping_strategies', 'distractions', "
    "'people_to_ask', 'professionals', 'safe_environment'"
)
EACH_A_LIST = " AND ".join(
    f"jsonb_typeof(sections -> '{key}') = 'array'"
    for key in (
        "warning_signs",
        "coping_strategies",
        "distractions",
        "people_to_ask",
        "professionals",
        "safe_environment",
    )
)


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "safety_plans",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("sections", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"jsonb_typeof(sections) = 'object' AND sections ?& ARRAY[{KEYS}] "
            f"AND sections - ARRAY[{KEYS}] = '{{}}'::jsonb AND {EACH_A_LIST}",
            name=op.f("ck_safety_plans_sections_shape"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_safety_plans_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_safety_plans")),
    )
    # User data: forced RLS and explicit grants, as for every user-data table (CLAUDE.md).
    # DELETE is granted: deleting the plan is the person's right (spec 013 §2.3).
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON safety_plans TO {APP_ROLE}")
    op.execute("ALTER TABLE safety_plans ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE safety_plans FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY user_isolation ON safety_plans TO {APP_ROLE}
        USING (user_id = (SELECT current_app_user_id()))
        WITH CHECK (user_id = (SELECT current_app_user_id()))
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("safety_plans")
