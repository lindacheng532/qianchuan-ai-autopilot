"""Add account and plan scopes to monitor rules."""
from alembic import op
import sqlalchemy as sa

revision = "0003_rule_scope"
down_revision = "0002_rule_scheduler"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("monitor_rule")}
    if "account_ids" not in columns:
        op.add_column("monitor_rule", sa.Column("account_ids", sa.JSON(), nullable=True))
    if "ad_plan_ids" not in columns:
        op.add_column("monitor_rule", sa.Column("ad_plan_ids", sa.JSON(), nullable=True))


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("monitor_rule")}
    if "ad_plan_ids" in columns:
        op.drop_column("monitor_rule", "ad_plan_ids")
    if "account_ids" in columns:
        op.drop_column("monitor_rule", "account_ids")
