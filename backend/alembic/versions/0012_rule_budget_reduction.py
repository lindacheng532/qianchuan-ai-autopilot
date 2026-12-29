"""Add automatic budget reduction settings to monitor rules."""
from alembic import op
import sqlalchemy as sa

revision = "0012_rule_budget_reduction"
down_revision = "0011_ad_delivery_funnel_metrics"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("monitor_rule")}
    if "budget_decrease_percent" not in columns:
        op.add_column("monitor_rule", sa.Column(
            "budget_decrease_percent", sa.Numeric(5, 2), nullable=False, server_default=sa.text("20.00")
        ))
    if "min_daily_budget" not in columns:
        op.add_column("monitor_rule", sa.Column(
            "min_daily_budget", sa.Numeric(14, 2), nullable=False, server_default=sa.text("10.00")
        ))


def downgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("monitor_rule")}
    if "min_daily_budget" in columns:
        op.drop_column("monitor_rule", "min_daily_budget")
    if "budget_decrease_percent" in columns:
        op.drop_column("monitor_rule", "budget_decrease_percent")
