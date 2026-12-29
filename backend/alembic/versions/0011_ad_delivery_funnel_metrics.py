"""Add raw advertising delivery funnel counters."""
from alembic import op
import sqlalchemy as sa

revision = "0011_ad_delivery_funnel_metrics"
down_revision = "0010_monitor_rule_data_source"
branch_labels = None
depends_on = None


def _columns(table_name: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table_name)}


def upgrade() -> None:
    for table_name in ("ad_plan", "metric_snapshot"):
        columns = _columns(table_name)
        for column_name in ("impressions", "clicks", "conversion_orders"):
            if column_name not in columns:
                op.add_column(
                    table_name,
                    sa.Column(
                        column_name,
                        sa.Integer(),
                        nullable=False,
                        server_default=sa.text("0"),
                    ),
                )


def downgrade() -> None:
    for table_name in ("metric_snapshot", "ad_plan"):
        columns = _columns(table_name)
        for column_name in ("conversion_orders", "clicks", "impressions"):
            if column_name in columns:
                op.drop_column(table_name, column_name)
