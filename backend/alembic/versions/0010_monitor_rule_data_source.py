"""Bind each monitoring rule to Mock or platform data."""
from alembic import op
import sqlalchemy as sa

revision = "0010_monitor_rule_data_source"
down_revision = "0009_delivery_generated_ad_plans"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {item["name"] for item in sa.inspect(op.get_bind()).get_columns("monitor_rule")}
    if "is_mock" not in columns:
        op.add_column(
            "monitor_rule",
            sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.true()),
        )


def downgrade() -> None:
    columns = {item["name"] for item in sa.inspect(op.get_bind()).get_columns("monitor_rule")}
    if "is_mock" in columns:
        op.drop_column("monitor_rule", "is_mock")
