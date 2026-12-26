"""Create the first delivery-center persistence schema.

All execution records are simulation-only. This migration is additive and
intentionally keeps historical delivery data on downgrade.
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_delivery_center"
down_revision = "0005_product_center_foundation"
branch_labels = None
depends_on = None


def _tables():
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    tables = _tables()

    if "delivery_strategy" not in tables:
        op.create_table(
            "delivery_strategy",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(100), nullable=False),
            sa.Column("account_id", sa.Integer(), sa.ForeignKey("advertiser_account.id"), nullable=False),
            sa.Column("decision_mode", sa.String(30), nullable=False, server_default="AI_ASSISTED"),
            sa.Column("objective", sa.String(30), nullable=False, server_default="ROI"),
            sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
            sa.Column("rule_config", sa.JSON(), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("description", sa.String(1000), nullable=True),
            sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.CheckConstraint("decision_mode IN ('AI_AUTO', 'AI_ASSISTED', 'MANUAL')", name="ck_delivery_strategy_decision_mode"),
            sa.CheckConstraint("objective IN ('ROI', 'GMV', 'ORDERS')", name="ck_delivery_strategy_objective"),
            sa.CheckConstraint("status IN ('DRAFT', 'ACTIVE', 'PAUSED', 'ARCHIVED')", name="ck_delivery_strategy_status"),
            sa.CheckConstraint("version > 0", name="ck_delivery_strategy_version_positive"),
        )
        op.create_index("ix_delivery_strategy_account_status", "delivery_strategy", ["account_id", "status"])

    if "delivery_strategy_product" not in tables:
        op.create_table(
            "delivery_strategy_product",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("strategy_id", sa.Integer(), sa.ForeignKey("delivery_strategy.id"), nullable=False),
            sa.Column("account_product_id", sa.Integer(), sa.ForeignKey("account_product.id"), nullable=False),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("product.id"), nullable=False),
            sa.Column("priority", sa.Integer(), nullable=False, server_default="100"),
            sa.Column("target_roi", sa.Numeric(10, 4), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("strategy_id", "account_product_id", name="uq_delivery_strategy_account_product"),
            sa.CheckConstraint("priority >= 1", name="ck_delivery_strategy_product_priority_positive"),
            sa.CheckConstraint("target_roi IS NULL OR target_roi >= 0", name="ck_delivery_strategy_product_target_roi_nonnegative"),
        )
        op.create_index("ix_delivery_strategy_product_product_id", "delivery_strategy_product", ["product_id"])

    if "delivery_task" not in tables:
        op.create_table(
            "delivery_task",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("task_no", sa.String(50), nullable=False),
            sa.Column("strategy_id", sa.Integer(), sa.ForeignKey("delivery_strategy.id"), nullable=False),
            sa.Column("account_id", sa.Integer(), sa.ForeignKey("advertiser_account.id"), nullable=False),
            sa.Column("strategy_version", sa.Integer(), nullable=False),
            sa.Column("decision_mode", sa.String(30), nullable=False),
            sa.Column("objective", sa.String(30), nullable=False),
            sa.Column("strategy_snapshot", sa.JSON(), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
            sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("started_at", sa.DateTime(), nullable=True),
            sa.Column("completed_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("task_no", name="uq_delivery_task_task_no"),
            sa.CheckConstraint("status IN ('DRAFT', 'PENDING', 'RUNNING', 'PAUSED', 'COMPLETED', 'FAILED', 'CANCELLED')", name="ck_delivery_task_status"),
            sa.CheckConstraint("strategy_version > 0", name="ck_delivery_task_strategy_version_positive"),
        )
        op.create_index("ix_delivery_task_account_status", "delivery_task", ["account_id", "status"])
        op.create_index("ix_delivery_task_strategy_created", "delivery_task", ["strategy_id", "created_at"])

    if "delivery_task_product" not in tables:
        op.create_table(
            "delivery_task_product",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("task_id", sa.Integer(), sa.ForeignKey("delivery_task.id"), nullable=False),
            sa.Column("strategy_product_id", sa.Integer(), sa.ForeignKey("delivery_strategy_product.id"), nullable=True),
            sa.Column("account_product_id", sa.Integer(), sa.ForeignKey("account_product.id"), nullable=False),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("product.id"), nullable=False),
            sa.Column("product_name_snapshot", sa.String(200), nullable=False),
            sa.Column("priority", sa.Integer(), nullable=False, server_default="100"),
            sa.Column("target_roi", sa.Numeric(10, 4), nullable=True),
            sa.Column("cost_version_id", sa.Integer(), sa.ForeignKey("product_cost.id"), nullable=True),
            sa.Column("cost_snapshot", sa.JSON(), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("task_id", "product_id", name="uq_delivery_task_product"),
            sa.CheckConstraint("priority >= 1", name="ck_delivery_task_product_priority_positive"),
        )
        op.create_index("ix_delivery_task_product_account_product", "delivery_task_product", ["account_product_id"])

    if "delivery_budget_plan" not in tables:
        op.create_table(
            "delivery_budget_plan",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("task_id", sa.Integer(), sa.ForeignKey("delivery_task.id"), nullable=False),
            sa.Column("total_budget", sa.Numeric(14, 2), nullable=False),
            sa.Column("daily_budget", sa.Numeric(14, 2), nullable=False),
            sa.Column("allocation_mode", sa.String(20), nullable=False, server_default="MANUAL"),
            sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("task_id", name="uq_delivery_budget_plan_task"),
            sa.CheckConstraint("total_budget >= 0 AND daily_budget >= 0", name="ck_delivery_budget_plan_nonnegative"),
            sa.CheckConstraint("allocation_mode IN ('MANUAL', 'PRIORITY', 'AI_OPTIMIZED')", name="ck_delivery_budget_plan_allocation_mode"),
            sa.CheckConstraint("status IN ('DRAFT', 'ACTIVE', 'PAUSED', 'CLOSED')", name="ck_delivery_budget_plan_status"),
        )

    if "delivery_budget_allocation" not in tables:
        op.create_table(
            "delivery_budget_allocation",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("budget_plan_id", sa.Integer(), sa.ForeignKey("delivery_budget_plan.id"), nullable=False),
            sa.Column("task_product_id", sa.Integer(), sa.ForeignKey("delivery_task_product.id"), nullable=False),
            sa.Column("allocated_budget", sa.Numeric(14, 2), nullable=False),
            sa.Column("spent_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("budget_plan_id", "task_product_id", name="uq_delivery_budget_allocation_product"),
            sa.CheckConstraint("allocated_budget >= 0 AND spent_amount >= 0", name="ck_delivery_budget_allocation_nonnegative"),
        )
        op.create_index("ix_delivery_budget_allocation_task_product", "delivery_budget_allocation", ["task_product_id"])

    if "delivery_budget_adjustment" not in tables:
        op.create_table(
            "delivery_budget_adjustment",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("budget_plan_id", sa.Integer(), sa.ForeignKey("delivery_budget_plan.id"), nullable=False),
            sa.Column("allocation_id", sa.Integer(), sa.ForeignKey("delivery_budget_allocation.id"), nullable=True),
            sa.Column("adjustment_scope", sa.String(16), nullable=False),
            sa.Column("previous_amount", sa.Numeric(14, 2), nullable=False),
            sa.Column("new_amount", sa.Numeric(14, 2), nullable=False),
            sa.Column("reason", sa.String(500), nullable=False),
            sa.Column("operator_type", sa.String(20), nullable=False),
            sa.Column("operator_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.CheckConstraint("adjustment_scope IN ('PLAN', 'PRODUCT')", name="ck_delivery_budget_adjustment_scope"),
            sa.CheckConstraint("previous_amount >= 0 AND new_amount >= 0", name="ck_delivery_budget_adjustment_amounts_nonnegative"),
        )
        op.create_index("ix_delivery_budget_adjustment_plan_created", "delivery_budget_adjustment", ["budget_plan_id", "created_at"])

    if "delivery_decision" not in tables:
        op.create_table(
            "delivery_decision",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("task_id", sa.Integer(), sa.ForeignKey("delivery_task.id"), nullable=False),
            sa.Column("decision_type", sa.String(30), nullable=False),
            sa.Column("decision_source", sa.String(20), nullable=False),
            sa.Column("status", sa.String(30), nullable=False, server_default="GENERATED"),
            sa.Column("recommendation", sa.JSON(), nullable=False),
            sa.Column("reasoning", sa.String(4000), nullable=True),
            sa.Column("metrics_snapshot", sa.JSON(), nullable=False),
            sa.Column("reviewed_by", sa.Integer(), nullable=True),
            sa.Column("reviewed_at", sa.DateTime(), nullable=True),
            sa.Column("review_comment", sa.String(1000), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.CheckConstraint("decision_source IN ('AI', 'HUMAN')", name="ck_delivery_decision_source"),
            sa.CheckConstraint("status IN ('GENERATED', 'PENDING_REVIEW', 'APPROVED', 'REJECTED', 'EXECUTING', 'EXECUTED', 'FAILED')", name="ck_delivery_decision_status"),
        )
        op.create_index("ix_delivery_decision_task_created", "delivery_decision", ["task_id", "created_at"])
        op.create_index("ix_delivery_decision_status", "delivery_decision", ["status"])

    if "delivery_execution_record" not in tables:
        op.create_table(
            "delivery_execution_record",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("execution_no", sa.String(50), nullable=False),
            sa.Column("idempotency_key", sa.String(100), nullable=False),
            sa.Column("task_id", sa.Integer(), sa.ForeignKey("delivery_task.id"), nullable=False),
            sa.Column("decision_id", sa.Integer(), sa.ForeignKey("delivery_decision.id"), nullable=False),
            sa.Column("execution_type", sa.String(30), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),
            sa.Column("request_snapshot", sa.JSON(), nullable=False),
            sa.Column("result_snapshot", sa.JSON(), nullable=False),
            sa.Column("error_message", sa.String(2000), nullable=True),
            sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("started_at", sa.DateTime(), nullable=True),
            sa.Column("completed_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("execution_no", name="uq_delivery_execution_no"),
            sa.UniqueConstraint("idempotency_key", name="uq_delivery_execution_idempotency_key"),
            sa.CheckConstraint("status IN ('PENDING', 'RUNNING', 'SUCCEEDED', 'FAILED')", name="ck_delivery_execution_status"),
        )
        op.create_index("ix_delivery_execution_task_created", "delivery_execution_record", ["task_id", "created_at"])


def downgrade() -> None:
    # Non-destructive by policy: retain delivery decisions and execution history.
    pass
