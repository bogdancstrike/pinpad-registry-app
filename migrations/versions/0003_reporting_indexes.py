"""Add the completed-stay reporting index.

Revision ID: 0003_reporting_indexes
Revises: 0002_room_demo_pin
"""
from alembic import op

revision = "0003_reporting_indexes"
down_revision = "0002_room_demo_pin"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_room_presence_exited_at", "room_presence", ["exited_at"], if_not_exists=True)


def downgrade() -> None:
    op.drop_index("ix_room_presence_exited_at", table_name="room_presence", if_exists=True)
