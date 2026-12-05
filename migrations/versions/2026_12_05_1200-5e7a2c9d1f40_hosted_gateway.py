"""local-only setting and hosted-call audit log (spec 012)

Revision ID: 5e7a2c9d1f40
Revises: 0b5d619b7c88
Create Date: 2026-12-05 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "5e7a2c9d1f40"
down_revision: str | Sequence[str] | None = "0b5d619b7c88"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "lumen_app"
# Written out rather than imported: a migration must not change when the code does.
FEATURES = ("rehydration_measurement",)
# Every outcome but storage_failed, which by definition can't be written (spec 012 §2.1).
OUTCOMES = (
    "sending",
    "sent",
    "local_only",
    "not_configured",
    "redaction_unavailable",
    "provider_failed",
    "bad_reply",
)
BLOCKED = "('local_only', 'not_configured', 'redaction_unavailable')"


def _protect(table: str) -> None:
    """User data: forced RLS with the user_isolation policy, as for every user-data table."""
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY user_isolation ON {table} TO {APP_ROLE}
        USING (user_id = (SELECT current_app_user_id()))
        WITH CHECK (user_id = (SELECT current_app_user_id()))
        """
    )


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "user_settings",
        sa.Column("user_id", sa.UUID(), nullable=False),
        # No row means local-only (Q5); the first change creates the row.
        sa.Column("local_only", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_settings_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_user_settings")),
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON user_settings TO {APP_ROLE}")
    _protect("user_settings")

    op.create_table(
        "hosted_calls",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("feature", postgresql.ENUM(*FEATURES, name="hosted_feature"), nullable=False),
        sa.Column("outcome", postgresql.ENUM(*OUTCOMES, name="hosted_outcome"), nullable=False),
        sa.Column("provider", sa.Text(), nullable=True),
        sa.Column("model", sa.Text(), nullable=True),
        sa.Column("placeholder_counts", postgresql.JSONB(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        # Tier 1, exactly as sent (Q7). A blocked attempt sent nothing, so it has no text and no
        # model; anything that reached the sending step has both. This also stops a sent row
        # from being turned into a blocked one.
        sa.Column("sent_text", sa.Text(), nullable=True),
        sa.CheckConstraint(
            f"(outcome IN {BLOCKED}) = (sent_text IS NULL) "
            "AND (sent_text IS NULL) = (provider IS NULL) "
            "AND (provider IS NULL) = (model IS NULL)",
            name=op.f("ck_hosted_calls_blocked_sent_nothing"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_hosted_calls_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_hosted_calls")),
    )
    # Newest first, paged on (started_at, id) (spec 012 §2.4).
    op.create_index(
        "ix_hosted_calls_user_id_started_at_id",
        "hosted_calls",
        ["user_id", sa.text("started_at DESC"), sa.text("id DESC")],
    )
    # The record can't be rewritten or deleted by the app: only a call's ending is updated, and
    # rows go only with the account (spec 012 §2.4).
    op.execute(f"GRANT SELECT, INSERT ON hosted_calls TO {APP_ROLE}")
    op.execute(
        "GRANT UPDATE (outcome, input_tokens, output_tokens, duration_ms) "
        f"ON hosted_calls TO {APP_ROLE}"
    )
    _protect("hosted_calls")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("hosted_calls")
    op.execute("DROP TYPE hosted_outcome")
    op.execute("DROP TYPE hosted_feature")
    op.drop_table("user_settings")
