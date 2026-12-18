"""Equip each room with at most one entry per kind."""

from alembic import op

revision = "003_equipment"
down_revision = "002_demo_accounts"


def upgrade():
    op.execute("""
        CREATE TABLE equipment (
            resource_id bigint REFERENCES rooms(id) ON DELETE CASCADE,
            kind varchar(32) CHECK (kind IN ('projector','whiteboard','video')),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (resource_id, kind)
        )
    """)
    op.create_index("rooms_by_equipment", "equipment", ["kind", "resource_id"])


def downgrade():
    op.drop_table("equipment")
