
import pytest

from database.connection import initialize_database
from database import connection as db_connection

from services.approval_service import (
    approve_invoice,
    reject_invoice,
    ApprovalError,
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated database for each test."""

    test_db = tmp_path / "test_invoices.db"

    monkeypatch.setattr(
        db_connection,
        "DATABASE_PATH",
        test_db
    )

    initialize_database()

    with db_connection.get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO vendors (
                vendor_name,
                tax_id,
                status
            )
            VALUES (?, ?, ?)
            """,
            ("Test Vendor", "TEST-1001", "ACTIVE")
        )

        vendor_id = cursor.lastrowid

        cursor = conn.execute(
            """
            INSERT INTO invoices (
                vendor_id,
                invoice_number,
                processing_status
            )
            VALUES (?, ?, ?)
            """,
            (vendor_id, "TEST-INV-001", "VALIDATION_PENDING")
        )

        invoice_id = cursor.lastrowid

    return invoice_id


def test_approval_requires_reviewer(test_database):
    with pytest.raises(ApprovalError):
        approve_invoice(test_database, "")


def test_rejection_requires_reason(test_database):
    with pytest.raises(ApprovalError):
        reject_invoice(
            test_database,
            "Finance Reviewer",
            ""
        )


def test_successful_approval(test_database):
    result = approve_invoice(
        test_database,
        "Finance Reviewer"
    )

    assert result["success"] is True
    assert result["decision"] == "APPROVED"


def test_cannot_approve_twice(test_database):
    approve_invoice(
        test_database,
        "Finance Reviewer"
    )

    with pytest.raises(ApprovalError):
        approve_invoice(
            test_database,
            "Another Reviewer"
        )


def test_rejection_requires_valid_pending_invoice(test_database):
    reject_invoice(
        test_database,
        "Finance Reviewer",
        "Incorrect invoice amount"
    )

    with pytest.raises(ApprovalError):
        approve_invoice(
            test_database,
            "Another Reviewer"
        )
