from decimal import Decimal

from schemas.invoice import InvoiceData, InvoiceLineItem
from tools.validation_tools import to_decimal, validate_invoice

def create_valid_invoice():

    return InvoiceData(
        vendor_name="ABC Technologies",
        invoice_number="INV-1001",
        invoice_date="2026-12-01",
        due_date="2026-12-31",
        purchase_order_number="PO-5001",
        currency="USD",
        subtotal="1000.00",
        tax_amount="150.00",
        discount_amount="50.00",
        grand_total="1100.00",
        line_items=[
            InvoiceLineItem(
                description="Product A",
                quantity="2",
                unit_price="250.00",
                line_total="500.00"
            ),
            InvoiceLineItem(
                description="Product B",
                quantity="1",
                unit_price="300.00",
                line_total="300.00"
            ),
            InvoiceLineItem(
                description="Product C",
                quantity="2",
                unit_price="100.00",
                line_total="200.00"
            )
        ]
    )


def test_valid_invoice():

    invoice = create_valid_invoice()

    results = validate_invoice(invoice)

    failures = [
        result for result in results
        if result["status"] == "FAIL"
    ]

    assert failures == []


def test_incorrect_grand_total():

    invoice = create_valid_invoice()

    invoice.grand_total = "1300.00"

    results = validate_invoice(invoice)

    grand_total_results = [
        result for result in results
        if result["check_name"] == "Grand Total Reconciliation"
    ]

    assert grand_total_results[0]["status"] == "FAIL"


def test_invalid_invoice_date():

    invoice = create_valid_invoice()

    invoice.invoice_date = "2026-15-40"

    results = validate_invoice(invoice)

    date_results = [
        result for result in results
        if result["check_name"] == "Invoice Date"
    ]

    assert date_results[0]["status"] == "FAIL"


def test_line_item_mismatch():

    invoice = create_valid_invoice()

    invoice.line_items[0].line_total = "450.00"

    results = validate_invoice(invoice)

    line_results = [
        result for result in results
        if result["check_name"] == "Line Item 1"
    ]

    assert line_results[0]["status"] == "FAIL"


def test_currency_code_amounts_are_valid():
    assert to_decimal("USD 1,000.00") == Decimal("1000.00")
    assert to_decimal("1,000.00 USD") == Decimal("1000.00")


def test_invalid_currency_amount_remains_invalid():
    assert to_decimal("USD unknown") is None
    
    
