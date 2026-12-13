"""Additive migration. Never automatically delete conflicting historical payments."""
from sqlalchemy import text


def migrate(engine) -> None:
    if engine.dialect.name != "postgresql":
        return
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE payments ADD COLUMN IF NOT EXISTS stripe_create_params TEXT"))
        duplicate = conn.execute(text("""
            SELECT order_id FROM payments WHERE status = 'PENDING'
            GROUP BY order_id HAVING COUNT(*) > 1 LIMIT 1
        """)).first()
        if duplicate:
            raise RuntimeError("Multiple historical PENDING payments: reconcile with Stripe before upgrading")
        conn.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_payment_pending_order
            ON payments (order_id) WHERE status = 'PENDING'
        """))
