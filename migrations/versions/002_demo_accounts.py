"""Demo users for the supplied acceptance suite."""

from alembic import op
from sqlalchemy import Boolean, String, column, table

revision = "002_demo_accounts"
down_revision = "001_core"


def upgrade():
    users = table(
        "users",
        column("username", String),
        column("password_hash", String),
        column("is_admin", Boolean),
    )
    op.bulk_insert(
        users,
        [
            {
                "username": "alice",
                "is_admin": False,
                "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$60fYq/t0JezhQ27PeW7sMQ$4KoqIzj9TXivaPueBsmCB5T3/g+rPRaPLr0k6+4cyVs",
            },
            {
                "username": "bob",
                "is_admin": False,
                "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$bQdrHyBciIRnRaE1Mn5yeQ$JjjywXJUFnjSPY6vIpWqzJtYDHGXWp/tjDSMr72HKNs",
            },
            {
                "username": "admin",
                "is_admin": True,
                "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$b+84Kww2/wGJGxUrz8pmrA$Nuspj8/8J3EuR4HB4lhwlmvi9mm5lfGWkdOJXpLhu0Q",
            },
        ],
    )


def downgrade():
    op.execute("DELETE FROM users WHERE username IN ('alice','bob','admin')")
