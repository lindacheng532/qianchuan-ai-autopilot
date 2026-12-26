"""Add account-level delivery budget and risk guardrails."""
from alembic import op
import sqlalchemy as sa

revision = "0007_delivery_account_config"
down_revision = "0006_delivery_center"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "delivery_account_config" not in tables:
        op.create_table(
            "delivery_account_config",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("account_id", sa.Integer(), sa.ForeignKey("advertiser_account.id"), nullable=False),
            sa.Column("default_decision_mode", sa.String(30), nullable=False, server_default="AI_ASSISTED"),
            sa.Column("daily_budget_limit", sa.Numeric(14, 2), nullable=False, server_default="5000.00"),
            sa.Column("total_budget_limit", sa.Numeric(14, 2), nullable=False, server_default="50000.00"),
            sa.Column("product_budget_limit", sa.Numeric(14, 2), nullable=False, server_default="2000.00"),
            sa.Column("min_roi", sa.Numeric(10, 4), nullable=False, server_default="1.0000"),
            sa.Column("max_active_products", sa.Integer(), nullable=False, server_default="100"),
            sa.Column("risk_config", sa.JSON(), nullable=False),
            sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("account_id", name="uq_delivery_account_config_account"),
            sa.CheckConstraint("default_decision_mode IN ('AI_AUTO', 'AI_ASSISTED', 'MANUAL')", name="ck_delivery_account_config_mode"),
            sa.CheckConstraint("daily_budget_limit > 0 AND total_budget_limit > 0 AND product_budget_limit > 0", name="ck_delivery_account_config_budget_positive"),
            sa.CheckConstraint("min_roi >= 0 AND max_active_products > 0", name="ck_delivery_account_config_risk_positive"),
            sa.CheckConstraint("daily_budget_limit <= total_budget_limit AND product_budget_limit <= total_budget_limit", name="ck_delivery_account_config_budget_hierarchy"),
        )


def downgrade() -> None:
    # Preserve account guardrail configuration for non-destructive downgrade policy.
    pass
