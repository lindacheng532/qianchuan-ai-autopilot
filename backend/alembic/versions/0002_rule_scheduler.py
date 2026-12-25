"""Add per-rule scheduler checkpoint, safely handling fresh and upgraded databases."""
from alembic import op
import sqlalchemy as sa

revision = "0002_rule_scheduler"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("monitor_rule")}
    if "last_checked_at" not in columns:
        op.add_column("monitor_rule", sa.Column("last_checked_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("monitor_rule")}
    if "last_checked_at" in columns:
        op.drop_column("monitor_rule", "last_checked_at")
