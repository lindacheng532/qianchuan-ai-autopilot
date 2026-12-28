"""Link internally generated ad plans to delivery tasks and executions."""
from alembic import op
import sqlalchemy as sa

revision = "0009_delivery_generated_ad_plans"
down_revision = "0008_qianchuan_login_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("ad_plan")}

    if "delivery_task_id" not in columns:
        op.add_column(
            "ad_plan",
            sa.Column("delivery_task_id", sa.Integer(), nullable=True),
        )
        op.create_foreign_key(
            "fk_ad_plan_delivery_task",
            "ad_plan",
            "delivery_task",
            ["delivery_task_id"],
            ["id"],
        )

    if "delivery_execution_id" not in columns:
        op.add_column(
            "ad_plan",
            sa.Column("delivery_execution_id", sa.Integer(), nullable=True),
        )
        op.create_foreign_key(
            "fk_ad_plan_delivery_execution",
            "ad_plan",
            "delivery_execution_record",
            ["delivery_execution_id"],
            ["id"],
        )

    if "daily_budget" not in columns:
        op.add_column(
            "ad_plan",
            sa.Column("daily_budget", sa.Numeric(14, 2), nullable=True),
        )

    constraints = {
        item.get("name")
        for item in sa.inspect(op.get_bind()).get_unique_constraints("ad_plan")
    }
    if "uq_ad_plan_execution_product" not in constraints:
        op.create_unique_constraint(
            "uq_ad_plan_execution_product",
            "ad_plan",
            ["delivery_execution_id", "product_id"],
        )
    indexes = {item["name"] for item in sa.inspect(op.get_bind()).get_indexes("ad_plan")}
    if "ix_ad_plan_delivery_task_id" not in indexes:
        op.create_index("ix_ad_plan_delivery_task_id", "ad_plan", ["delivery_task_id"])


def downgrade() -> None:
    # Preserve generated plan history; downgrade intentionally does not drop columns.
    pass
