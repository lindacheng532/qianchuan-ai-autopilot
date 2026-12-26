"""Add idempotent historical metric snapshots."""
from alembic import op
import sqlalchemy as sa

revision = "0004_metric_snapshots"
down_revision = "0003_rule_scope"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "metric_snapshot" not in inspector.get_table_names():
        op.create_table(
            "metric_snapshot",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("account_id", sa.Integer(), sa.ForeignKey("advertiser_account.id"), nullable=False),
            sa.Column("ad_plan_id", sa.Integer(), sa.ForeignKey("ad_plan.id"), nullable=False),
            sa.Column("plan_id", sa.String(length=64), nullable=False),
            sa.Column("stat_window", sa.String(length=32), nullable=False),
            sa.Column("spend", sa.Numeric(14, 2), nullable=False),
            sa.Column("revenue", sa.Numeric(14, 2), nullable=False),
            sa.Column("roi", sa.Numeric(10, 4), nullable=False),
            sa.Column("source_updated_at", sa.DateTime(), nullable=True),
            sa.Column("captured_at", sa.DateTime(), nullable=False),
            sa.Column("capture_bucket", sa.DateTime(), nullable=False),
            sa.Column("quality_status", sa.String(length=16), nullable=False, server_default="OK"),
            sa.Column("quality_flags", sa.JSON(), nullable=False),
            sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.UniqueConstraint("ad_plan_id", "capture_bucket", name="uq_metric_snapshot_plan_bucket"),
        )

    inspector = sa.inspect(op.get_bind())
    indexes = {index["name"] for index in inspector.get_indexes("metric_snapshot")}
    for name, column in (
        ("ix_metric_snapshot_account_id", "account_id"),
        ("ix_metric_snapshot_ad_plan_id", "ad_plan_id"),
        ("ix_metric_snapshot_plan_id", "plan_id"),
        ("ix_metric_snapshot_captured_at", "captured_at"),
    ):
        if name not in indexes:
            op.create_index(name, "metric_snapshot", [column], unique=False)


def downgrade() -> None:
    # Keep historical business data intact; this migration intentionally has no destructive downgrade.
    pass
