"""Baseline existing schema and create missing tables.

This baseline is intentionally safe for databases created by earlier app versions:
create_all(checkfirst=True) leaves existing tables and their data untouched.
"""
from alembic import op

from app.db.base import Base
from app import models  # noqa: F401 - register model metadata

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)


def downgrade() -> None:
    # Baseline migration is non-destructive; dropping tables here could erase user data.
    pass
