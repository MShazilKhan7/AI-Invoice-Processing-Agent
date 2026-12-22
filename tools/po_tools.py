
import re
from decimal import Decimal, InvalidOperation

from database.connection import get_connection


# Small tolerance for monetary comparisons (one cent)
TOLERANCE = Decimal("0.01")


def to_decimal(value):
    """Convert monetary or quantity values into Decimal safely."""
    if value is None:
        return None

    try:
        cleaned = str(value).strip()
        cleaned = cleaned.replace(",", "").replace("$", "")
        cleaned = cleaned.replace("USD", "").strip()

        if cleaned.startswith("(") and cleaned.endswith(")"):
            cleaned = "-" + cleaned[1:-1]

        return Decimal(cleaned)

    except (InvalidOperation, ValueError):
        return None


def normalize_description(value):
    """Normalize descriptions to support basic text matching."""
    if not value:
        return ""

    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def add_check(checks, name, status, message):
    """Add an individual PO validation result."""
    checks.append({
        "check_name": name,
        "status": status,
        "message": message
    })


def build_result(checks):
    """Calculate the overall result from individual checks."""
    statuses = [check["status"] for check in checks]

    if "FAIL" in statuses:
        overall_status = "FAIL"
    elif "WARNING" in statuses or "NOT_CHECKED" in statuses:
        overall_status = "WARNING"
    else:
        overall_status = "PASS"

    return {
        "status": overall_status,
        "checks": checks,
        "pass_count": statuses.count("PASS"),
        "fail_count": statuses.count("FAIL"),
        "warning_count": statuses.count("WARNING")
    }


def match_purchase_order(invoice, vendor_id):
    """
    Compare an extracted invoice against its purchase order.

    Checks:
    1. PO existence
    2. Vendor identity
    3. PO status
    4. Currency
    5. Total amount
    6. Line-item descriptions, quantities, and unit prices
    """

    checks = []

    po_number = invoice.purchase_order_number

    # 1. Check whether invoice contains a PO number
    if not po_number:
        add_check(
            checks,
            "PO Number",
            "FAIL",
            "Invoice does not contain a purchase order number."
        )
        return build_result(checks)

    # 2. Retrieve the purchase order from the database
    with get_connection() as connection:

        po = connection.execute(
            """
            SELECT *
            FROM purchase_orders
            WHERE UPPER(TRIM(po_number)) = UPPER(TRIM(?))
            """,
            (po_number,)
        ).fetchone()

        if po is None:
            add_check(
                checks,
                "PO Existence",
                "FAIL",
                f"Purchase order {po_number} was not found."
            )
            return build_result(checks)

        po_items = connection.execute(
            """
            SELECT *
            FROM purchase_order_items
            WHERE purchase_order_id = ?
            """,
            (po["purchase_order_id"],)
        ).fetchall()

    # 3. Verify vendor identity
    if vendor_id is None:
        add_check(
            checks,
            "PO Vendor",
            "WARNING",
            "Cannot verify PO vendor because invoice vendor is unverified."
        )

    elif vendor_id == po["vendor_id"]:
        add_check(
            checks,
            "PO Vendor",
            "PASS",
            "Invoice vendor matches the purchase order vendor."
        )

    else:
        add_check(
            checks,
            "PO Vendor",
            "FAIL",
            "Invoice vendor does not match the purchase order vendor."
        )

    # 4. Check purchase order status
    if po["status"] == "OPEN":
        add_check(
            checks,
            "PO Status",
            "PASS",
            "Purchase order is open."
        )
    else:
        add_check(
            checks,
            "PO Status",
            "FAIL",
            f"Purchase order status is {po['status']}."
        )

    # 5. Compare invoice and PO currencies
    invoice_currency = (invoice.currency or "").strip().upper()
    po_currency = (po["currency"] or "").strip().upper()

    if not invoice_currency:
        add_check(
            checks,
            "Currency",
            "WARNING",
            "Invoice currency is missing."
        )

    elif invoice_currency == po_currency:
        add_check(
            checks,
            "Currency",
            "PASS",
            f"Currency matches: {invoice_currency}."
        )

    else:
        add_check(
            checks,
            "Currency",
            "FAIL",
            f"Invoice currency {invoice_currency} "
            f"does not match PO currency {po_currency}."
        )

    # 6. Compare invoice and PO total amounts
    invoice_total = to_decimal(invoice.grand_total)
    po_total = to_decimal(po["total_amount"])

    if invoice_total is None or po_total is None:
        add_check(
            checks,
            "Total Amount",
            "WARNING",
            "Cannot compare invoice and PO totals."
        )

    elif abs(invoice_total - po_total) <= TOLERANCE:
        add_check(
            checks,
            "Total Amount",
            "PASS",
            "Invoice total matches the purchase order total."
        )

    else:
        add_check(
            checks,
            "Total Amount",
            "FAIL",
            f"Invoice total is {invoice_total}; "
            f"PO total is {po_total}."
        )

    # 7. Match invoice line items against PO line items
    remaining_po_items = {
        normalize_description(item["description"]): item
        for item in po_items
    }

    invoice_items = invoice.line_items or []

    if not invoice_items:
        add_check(
            checks,
            "Line Items",
            "WARNING",
            "Invoice does not contain readable line items."
        )

    else:
        item_failures = []
        item_warnings = []
        matched_count = 0

        for invoice_item in invoice_items:

            description = normalize_description(
                invoice_item.description
            )

            if not description:
                item_warnings.append(
                    "An invoice item has no readable description."
                )
                continue

            po_item = remaining_po_items.get(description)

            if po_item is None:
                item_failures.append(
                    f"Item '{invoice_item.description}' "
                    "was not found in the PO."
                )
                continue

            # Remove matched item to avoid matching it twice
            remaining_po_items.pop(description)

            invoice_quantity = to_decimal(invoice_item.quantity)
            po_quantity = to_decimal(po_item["quantity"])

            invoice_price = to_decimal(invoice_item.unit_price)
            po_price = to_decimal(po_item["unit_price"])

            if None in (
                invoice_quantity,
                po_quantity,
                invoice_price,
                po_price
            ):
                item_warnings.append(
                    f"Could not compare quantity or price for "
                    f"'{invoice_item.description}'."
                )
                continue

            if invoice_quantity != po_quantity:
                item_failures.append(
                    f"Quantity mismatch for '{invoice_item.description}': "
                    f"invoice {invoice_quantity}, PO {po_quantity}."
                )
                continue

            if abs(invoice_price - po_price) > TOLERANCE:
                item_failures.append(
                    f"Unit price mismatch for '{invoice_item.description}': "
                    f"invoice {invoice_price}, PO {po_price}."
                )
                continue

            matched_count += 1

        # Identify PO items missing from the invoice
        if remaining_po_items:
            for item in remaining_po_items.values():
                item_failures.append(
                    f"PO item '{item['description']}' "
                    "is missing from the invoice."
                )

        if item_failures:
            add_check(
                checks,
                "Line Items",
                "FAIL",
                " ".join(item_failures)
            )

        elif item_warnings:
            add_check(
                checks,
                "Line Items",
                "WARNING",
                " ".join(item_warnings)
            )

        else:
            add_check(
                checks,
                "Line Items",
                "PASS",
                f"All {matched_count} invoice items match the PO."
            )

    return build_result(checks)
