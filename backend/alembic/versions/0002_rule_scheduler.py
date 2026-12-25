"""Add per-rule scheduler checkpoint."""
from alembic import op
import sqlalchemy as sa

revision = "0002_rule_scheduler"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("monitor_rule", sa.Column("last_checked_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("monitor_rule", "last_checked_at")
