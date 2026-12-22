
from database.connection import (
    get_connection,
    initialize_database
)


def seed_vendors():
    """Insert or update development vendor records."""

    vendors = [
        ("ABC Technologies", "TAX-1001", "ACTIVE"),
        ("Global Supplies Ltd", "TAX-1002", "ACTIVE"),
        ("Future Systems", "TAX-1003", "INACTIVE"),
        ("Blocked Trading Co", "TAX-1004", "BLOCKED"),
    ]

    with get_connection() as connection:
        for vendor_name, tax_id, status in vendors:
            connection.execute(
                """
                INSERT INTO vendors (
                    vendor_name,
                    tax_id,
                    status
                )
                VALUES (?, ?, ?)
                ON CONFLICT(tax_id) DO UPDATE SET
                    vendor_name = excluded.vendor_name,
                    status = excluded.status
                """,
                (vendor_name, tax_id, status)
            )


def seed_purchase_orders():
    """Insert or update development purchase orders."""

    with get_connection() as connection:

        # Find the vendor associated with PO-5001
        vendor = connection.execute(
            """
            SELECT vendor_id
            FROM vendors
            WHERE tax_id = ?
            """,
            ("TAX-1001",)
        ).fetchone()

        if vendor is None:
            raise RuntimeError(
                "ABC Technologies vendor was not found."
            )

        vendor_id = vendor["vendor_id"]

        # Insert or update the purchase order
        connection.execute(
            """
            INSERT INTO purchase_orders (
                po_number,
                vendor_id,
                currency,
                total_amount,
                status
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(po_number) DO UPDATE SET
                vendor_id = excluded.vendor_id,
                currency = excluded.currency,
                total_amount = excluded.total_amount,
                status = excluded.status
            """,
            (
                "PO-5001",
                vendor_id,
                "USD",
                "1000.00",
                "OPEN"
            )
        )

        # Retrieve the purchase order ID
        po = connection.execute(
            """
            SELECT purchase_order_id
            FROM purchase_orders
            WHERE po_number = ?
            """,
            ("PO-5001",)
        ).fetchone()

        po_id = po["purchase_order_id"]

        # Reset existing PO line items before reseeding
        connection.execute(
            """
            DELETE FROM purchase_order_items
            WHERE purchase_order_id = ?
            """,
            (po_id,)
        )

        # Insert the correct line items
        items = [
            (po_id, "Laptop", "2", "400.00", "800.00"),
            (po_id, "Keyboard", "2", "100.00", "200.00"),
        ]

        connection.executemany(
            """
            INSERT INTO purchase_order_items (
                purchase_order_id,
                description,
                quantity,
                unit_price,
                line_total
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            items
        )


def seed_database():
    """Initialize database and seed all development records."""

    initialize_database()
    seed_vendors()
    seed_purchase_orders()


if __name__ == "__main__":
    seed_database()
    print("Vendors and purchase orders seeded successfully.")
