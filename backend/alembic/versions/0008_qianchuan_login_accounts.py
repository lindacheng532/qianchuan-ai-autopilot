"""Add Qianchuan login accounts and ownership links for stores."""
from alembic import op
import sqlalchemy as sa

revision = "0008_qianchuan_login_accounts"
down_revision = "0007_delivery_account_config"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "qianchuan_login_account",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("platform", sa.String(32), nullable=False, server_default="QIANCHUAN"),
        sa.Column("login_name", sa.String(128), nullable=False),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("external_user_id", sa.String(96), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="ACTIVE"),
        sa.Column("authorization_status", sa.String(24), nullable=False, server_default="UNAUTHORIZED"),
        sa.Column("authorization_method", sa.String(32), nullable=False, server_default="OFFICIAL_OAUTH"),
        sa.Column("authorized_at", sa.DateTime(), nullable=True),
        sa.Column("token_expires_at", sa.DateTime(), nullable=True),
        sa.Column("remark", sa.String(255), nullable=True),
        sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("platform", "login_name", name="uq_login_account_platform_name"),
        sa.UniqueConstraint("external_user_id", name="uq_qianchuan_login_external_user"),
    )
    op.create_index("ix_login_account_status", "qianchuan_login_account", ["status"])

    op.create_table(
        "login_account_advertiser_account",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("login_account_id", sa.Integer(), sa.ForeignKey("qianchuan_login_account.id"), nullable=False),
        sa.Column("advertiser_account_id", sa.Integer(), sa.ForeignKey("advertiser_account.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("login_account_id", "advertiser_account_id", name="uq_login_advertiser_account"),
    )
    op.create_index(
        "ix_login_advertiser_advertiser_id",
        "login_account_advertiser_account",
        ["advertiser_account_id"],
    )

    with op.batch_alter_table("store") as batch_op:
        batch_op.add_column(sa.Column("login_account_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_store_login_account",
            "qianchuan_login_account",
            ["login_account_id"],
            ["id"],
        )
        batch_op.create_index("ix_store_login_account_id", ["login_account_id"])


def downgrade() -> None:
    with op.batch_alter_table("store") as batch_op:
        batch_op.drop_index("ix_store_login_account_id")
        batch_op.drop_constraint("fk_store_login_account", type_="foreignkey")
        batch_op.drop_column("login_account_id")
    op.drop_index("ix_login_advertiser_advertiser_id", table_name="login_account_advertiser_account")
    op.drop_table("login_account_advertiser_account")
    op.drop_index("ix_login_account_status", table_name="qianchuan_login_account")
    op.drop_table("qianchuan_login_account")
