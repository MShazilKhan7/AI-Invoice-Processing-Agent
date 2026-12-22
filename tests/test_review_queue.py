import pytest

from database import connection as db_connection
from database.connection import initialize_database
from services.approval_service import get_review_queue, get_invoice_detail


@pytest.fixture
def review_database(tmp_path, monkeypatch):
    monkeypatch.setattr(db_connection, "DATABASE_PATH", tmp_path / "review.db")
    initialize_database()
    with db_connection.get_connection() as conn:
        vendor = conn.execute(
            "INSERT INTO vendors (vendor_name, tax_id, status) VALUES (?, ?, ?)",
            ("Test Vendor", "TAX-TEST", "ACTIVE"),
        )
        vendor_id = vendor.lastrowid
        conn.execute(
            """
            INSERT INTO invoices (
                vendor_id, invoice_number, invoice_date, currency, grand_total,
                processing_status, filename, document_path, invoice_data_json,
                validation_results_json, vendor_result_json, duplicate_result_json,
                po_result_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                vendor_id, "INV-100", "2026-12-22", "USD", "125.00",
                "VALIDATION_PENDING", "invoice.pdf", "invoice_test.pdf",
                '{"vendor_name":"Test Vendor","purchase_order_number":"PO-1"}',
                '[{"check_name":"Subtotal","status":"PASS","message":"Valid"}]',
                '{"status":"VERIFIED","vendor_name":"Test Vendor"}',
                '{"is_duplicate":false,"message":"No duplicate"}',
                '{"status":"PASS","checks":[]}',
            ),
        )
    return tmp_path / "review.db"


def test_review_queue_and_detail(review_database):
    queue = get_review_queue()
    assert len(queue) == 1
    assert queue[0]["invoice_number"] == "INV-100"
    assert queue[0]["vendor_name"] == "Test Vendor"
    assert queue[0]["purchase_order_number"] == "PO-1"

    detail = get_invoice_detail(queue[0]["invoice_id"])
    assert detail["invoice_data_json"]
    assert detail["document_path"] == "invoice_test.pdf"
