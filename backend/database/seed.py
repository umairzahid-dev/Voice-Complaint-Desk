from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlmodel import Session, select

from database.session import engine
from models import Order, OrderItem


SEED_ORDERS = [
    {
        "order_number": "VCD-ORD-1001",
        "customer_name": "Amina Shah",
        "customer_email": "amina@example.com",
        "order_status": "delivered",
        "ordered_at": datetime.now(timezone.utc) - timedelta(days=8),
        "items": [
            ("Everyday Denim Jacket", "Size M, Blue", 1, Decimal("6499.00")),
            ("Cotton Tee", "Size M, White", 2, Decimal("1899.00")),
        ],
    },
    {
        "order_number": "VCD-ORD-1002",
        "customer_name": "Bilal Ahmed",
        "customer_email": "bilal@example.com",
        "order_status": "shipped",
        "ordered_at": datetime.now(timezone.utc) - timedelta(days=3),
        "items": [
            ("Classic Hoodie", "Size L, Charcoal", 1, Decimal("4599.00")),
        ],
    },
    {
        "order_number": "VCD-ORD-1003",
        "customer_name": "Sara Khan",
        "customer_email": "sara@example.com",
        "order_status": "processing",
        "ordered_at": datetime.now(timezone.utc) - timedelta(days=1),
        "items": [
            ("Linen Shirt", "Size S, Sand", 1, Decimal("3899.00")),
        ],
    },
    {
        "order_number": "VCD-ORD-1004",
        "customer_name": "Noor Ahmed",
        "customer_email": "noor@example.com",
        "order_status": "processing",
        "ordered_at": datetime.now(timezone.utc) - timedelta(days=1),
        "items": [
            ("Relaxed Utility Jacket", "Size M, Washed black", 1, Decimal("128.00")),
            ("Heavyweight Box Tee", "Size L, Chalk", 2, Decimal("42.00")),
        ],
    },
    {
        "order_number": "VCD-ORD-1005",
        "customer_name": "Maya Patel",
        "customer_email": "maya@example.com",
        "order_status": "shipped",
        "ordered_at": datetime.now(timezone.utc) - timedelta(days=3),
        "items": [
            ("Straight Leg Denim", "Size 28, Vintage indigo", 1, Decimal("96.00")),
            ("Wide Fit Trouser", "Size 30, Graphite", 1, Decimal("74.00")),
        ],
    },
    {
        "order_number": "VCD-ORD-1006",
        "customer_name": "Omar Farooq",
        "customer_email": "omar@example.com",
        "order_status": "delivered",
        "ordered_at": datetime.now(timezone.utc) - timedelta(days=7),
        "items": [
            ("Everyday Overshirt", "Size L, Stone", 1, Decimal("89.00")),
            ("Core Logo Sweatshirt", "Size L, Ash grey", 1, Decimal("78.00")),
        ],
    },
]


def seed_orders() -> None:
    with Session(engine) as session:
        for data in SEED_ORDERS:
            existing_order = session.exec(
                select(Order).where(
                    Order.order_number == data["order_number"]
                )
            ).first()

            if existing_order:
                print(f"Already exists: {data['order_number']}")
                continue

            order = Order(
                order_number=data["order_number"],
                customer_name=data["customer_name"],
                customer_email=data["customer_email"],
                order_status=data["order_status"],
                ordered_at=data["ordered_at"],
            )
            session.add(order)
            session.flush()

            if order.id is None:
                raise RuntimeError("Order ID was not generated.")

            for product_name, variant, quantity, unit_price in data["items"]:
                session.add(
                    OrderItem(
                        order_id=order.id,
                        product_name=product_name,
                        variant=variant,
                        quantity=quantity,
                        unit_price=unit_price,
                    )
                )

        session.commit()

    print("Order seeding complete.")


if __name__ == "__main__":
    seed_orders()
