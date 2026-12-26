"""Create product-center foundational tables.

This migration is additive: it does not alter or remove existing tables.
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_product_center_foundation"
down_revision = "0004_metric_snapshots"
branch_labels = None
depends_on = None


def _tables():
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    tables = _tables()
    if "store" not in tables:
        op.create_table(
            "store",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("platform", sa.String(32), nullable=False, server_default="QIANCHUAN"),
            sa.Column("external_store_id", sa.String(96), nullable=False),
            sa.Column("store_name", sa.String(160), nullable=False),
            sa.Column("status", sa.String(24), nullable=False, server_default="ACTIVE"),
            sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("platform", "external_store_id", name="uq_store_platform_external"),
        )

    if "product" not in _tables():
        op.create_table(
            "product",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("platform", sa.String(32), nullable=False, server_default="QIANCHUAN"),
            sa.Column("external_product_id", sa.String(96), nullable=False),
            sa.Column("product_name", sa.String(200), nullable=False),
            sa.Column("product_code", sa.String(96), nullable=True),
            sa.Column("category", sa.String(96), nullable=True),
            sa.Column("status", sa.String(24), nullable=False, server_default="ACTIVE"),
            sa.Column("cover_image_url", sa.String(512), nullable=True),
            sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("platform", "external_product_id", name="uq_product_platform_external"),
        )
        op.create_index("ix_product_name", "product", ["product_name"], unique=False)

    # Preserve legacy product_name; product_id remains nullable until explicitly matched.
    inspector = sa.inspect(op.get_bind())
    ad_plan_columns = {column["name"] for column in inspector.get_columns("ad_plan")}
    if "product_id" not in ad_plan_columns:
        op.add_column("ad_plan", sa.Column("product_id", sa.Integer(), nullable=True))
        op.create_foreign_key(
            "fk_ad_plan_product_id_product", "ad_plan", "product", ["product_id"], ["id"]
        )
    ad_plan_indexes = {index["name"] for index in sa.inspect(op.get_bind()).get_indexes("ad_plan")}
    if "ix_ad_plan_product_id" not in ad_plan_indexes:
        op.create_index("ix_ad_plan_product_id", "ad_plan", ["product_id"], unique=False)

    if "store_product" not in _tables():
        op.create_table(
            "store_product",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("store_id", sa.Integer(), sa.ForeignKey("store.id"), nullable=False),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("product.id"), nullable=False),
            sa.Column("external_listing_id", sa.String(96), nullable=True),
            sa.Column("listing_status", sa.String(24), nullable=False, server_default="ACTIVE"),
            sa.Column("listed_at", sa.DateTime(), nullable=True),
            sa.Column("unlisted_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("store_id", "product_id", name="uq_store_product"),
        )
        op.create_index("ix_store_product_product_id", "store_product", ["product_id"], unique=False)

    if "account_product" not in _tables():
        op.create_table(
            "account_product",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("account_id", sa.Integer(), sa.ForeignKey("advertiser_account.id"), nullable=False),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("product.id"), nullable=False),
            sa.Column("status", sa.String(24), nullable=False, server_default="ACTIVE"),
            sa.Column("first_promoted_at", sa.DateTime(), nullable=True),
            sa.Column("last_promoted_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("account_id", "product_id", name="uq_account_product"),
        )
        op.create_index("ix_account_product_product_id", "account_product", ["product_id"], unique=False)

    if "product_cost" not in _tables():
        op.create_table(
            "product_cost",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("product.id"), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False),
            sa.Column("purchase_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
            sa.Column("packaging_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
            sa.Column("shipping_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
            sa.Column("platform_commission_rate", sa.Numeric(8, 5), nullable=False, server_default="0"),
            sa.Column("other_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
            sa.Column("effective_from", sa.DateTime(), nullable=False),
            sa.Column("effective_to", sa.DateTime(), nullable=True),
            sa.Column("change_reason", sa.String(255), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("product_id", "version", name="uq_product_cost_version"),
            sa.CheckConstraint("version > 0", name="ck_product_cost_version_positive"),
            sa.CheckConstraint(
                "purchase_cost >= 0 AND packaging_cost >= 0 AND shipping_cost >= 0 AND other_cost >= 0",
                name="ck_product_cost_amounts_nonnegative",
            ),
            sa.CheckConstraint(
                "platform_commission_rate >= 0 AND platform_commission_rate <= 1",
                name="ck_product_cost_commission_rate_range",
            ),
            sa.CheckConstraint(
                "effective_to IS NULL OR effective_to > effective_from",
                name="ck_product_cost_effective_range",
            ),
        )
        op.create_index(
            "ix_product_cost_product_effective", "product_cost",
            ["product_id", "effective_from"], unique=False,
        )

    if "product_metric_snapshot" not in _tables():
        op.create_table(
            "product_metric_snapshot",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("product_id", sa.Integer(), nullable=False),
            sa.Column("store_id", sa.Integer(), nullable=False),
            sa.Column("stat_window", sa.String(32), nullable=False, server_default="TODAY"),
            sa.Column("order_count", sa.Integer(), nullable=True),
            sa.Column("paid_order_count", sa.Integer(), nullable=True),
            sa.Column("gross_revenue", sa.Numeric(14, 2), nullable=True),
            sa.Column("refund_amount", sa.Numeric(14, 2), nullable=True),
            sa.Column("product_views", sa.Integer(), nullable=True),
            sa.Column("product_clicks", sa.Integer(), nullable=True),
            sa.Column("source", sa.String(32), nullable=False, server_default="MOCK"),
            sa.Column("source_updated_at", sa.DateTime(), nullable=True),
            sa.Column("captured_at", sa.DateTime(), nullable=False),
            sa.Column("quality_status", sa.String(16), nullable=False, server_default="UNKNOWN"),
            sa.Column("quality_flags", sa.JSON(), nullable=False),
            sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.ForeignKeyConstraint(
                ["store_id", "product_id"],
                ["store_product.store_id", "store_product.product_id"],
                name="fk_product_metric_store_product",
            ),
        )
        op.create_index(
            "ix_product_metric_product_captured", "product_metric_snapshot",
            ["product_id", "captured_at"], unique=False,
        )
        op.create_index(
            "ix_product_metric_store_captured", "product_metric_snapshot",
            ["store_id", "captured_at"], unique=False,
        )


def downgrade() -> None:
    # Deliberately non-destructive: product and cost history must not be dropped automatically.
    pass
