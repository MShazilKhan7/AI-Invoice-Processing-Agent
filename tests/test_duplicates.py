
import pytest

import database.connection as db

from database.connection import initialize_database, get_connection

from tools.duplicate_tools import (
    calculate_file_hash,
    check_duplicate_invoice,
    save_invoice_record
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):

    test_db_path = tmp_path / "test.db"

    monkeypatch.setattr(
        db,
        "DATABASE_PATH",
        test_db_path
    )

    initialize_database()

    with get_connection() as connection:

        connection.execute(
            """
            INSERT INTO vendors (vendor_name, tax_id, status)
            VALUES (?, ?, ?)
            """,
            ("ABC Technologies", "TAX-1001", "ACTIVE")
        )


def test_exact_file_duplicate(test_database):

    file_bytes = b"sample invoice content"

    file_hash = calculate_file_hash(file_bytes)

    save_invoice_record(
        vendor_id=1,
        invoice_number="INV-1001",
        invoice_date="2026-12-01",
        currency="USD",
        grand_total="1100.00",
        file_hash=file_hash
    )

    result = check_duplicate_invoice(
        vendor_id=1,
        invoice_number="INV-1001",
        file_hash=file_hash
    )

    assert result["is_duplicate"] is True
    assert result["duplicate_type"] == "EXACT_FILE"


def test_business_duplicate(test_database):

    save_invoice_record(
        vendor_id=1,
        invoice_number="INV-1001",
        invoice_date="2026-12-01",
        currency="USD",
        grand_total="1100.00",
        file_hash="hash_1"
    )

    result = check_duplicate_invoice(
        vendor_id=1,
        invoice_number="INV1001",
        file_hash="hash_2"
    )

    assert result["is_duplicate"] is True
    assert result["duplicate_type"] == "BUSINESS_DUPLICATE"


def test_new_invoice(test_database):

    result = check_duplicate_invoice(
        vendor_id=1,
        invoice_number="INV-2001",
        file_hash="new_hash"
    )

    assert result["is_duplicate"] is False


def test_file_hash_generation():

    hash_1 = calculate_file_hash(b"invoice content")
    hash_2 = calculate_file_hash(b"invoice content")

    assert hash_1 == hash_2
