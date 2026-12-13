"""Small additive migration for existing demo PostgreSQL volumes."""
from sqlalchemy import text


def migrate(engine) -> None:
    if engine.dialect.name != "postgresql":
        return
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS current_payment_id BIGINT"))
