from schemas.invoice import InvoiceData
from extraction.invoice_extractor import recover_missing_labeled_fields


def test_recover_missing_values_from_explicit_labeled_lines():
    invoice = InvoiceData(invoice_number="INV-TEST")
    text = "\n".join([
        "Invoice Date: 2026-12-01",
        "Due Date: 2026-12-31",
        "Subtotal: USD 1000.00",
        "Tax: USD 0.00",
        "Discount: USD 0.00",
        "Grand Total: USD 1000.00",
    ])

    recovered = recover_missing_labeled_fields(invoice, text)

    assert recovered.invoice_date == "2026-12-01"
    assert recovered.due_date == "2026-12-31"
    assert recovered.subtotal == "USD 1000.00"
    assert recovered.tax_amount == "USD 0.00"
    assert recovered.discount_amount == "USD 0.00"
    assert recovered.grand_total == "USD 1000.00"


def test_recovery_does_not_override_model_values_or_invent_fields():
    invoice = InvoiceData(invoice_date="2026-11-30", grand_total="950.00")
    text = "\n".join([
        "Invoice Date: 2026-12-01",
        "Grand Total: USD 1000.00",
        "Invoice Date noted in footer: 2026-12-01",
    ])

    recovered = recover_missing_labeled_fields(invoice, text)

    assert recovered.invoice_date == "2026-11-30"
    assert recovered.grand_total == "950.00"
    assert recovered.due_date is None
    assert recovered.tax_amount is None
