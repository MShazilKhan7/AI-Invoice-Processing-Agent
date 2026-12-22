
import pytest

import database.connection as db

from database.connection import initialize_database, get_connection
from tools.vendor_tools import verify_vendor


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

        connection.execute(
            """
            INSERT INTO vendors (vendor_name, tax_id, status)
            VALUES (?, ?, ?)
            """,
            ("Future Systems", "TAX-1002", "INACTIVE")
        )


def test_active_vendor_verification(test_database):

    result = verify_vendor(
        "ABC Technologies",
        "TAX-1001"
    )

    assert result["status"] == "VERIFIED"


def test_inactive_vendor_verification(test_database):

    result = verify_vendor(
        "Future Systems",
        "TAX-1002"
    )

    assert result["status"] == "INACTIVE"


def test_unknown_vendor(test_database):

    result = verify_vendor(
        "Unknown Company",
        "TAX-9999"
    )

    assert result["status"] == "MISMATCH"


def test_vendor_name_without_tax_id(test_database):

    result = verify_vendor(
        "ABC Technologies",
        None
    )

    assert result["status"] == "VERIFIED"


def test_tax_id_name_mismatch(test_database):

    result = verify_vendor(
        "Future Systems",
        "TAX-1001"
    )

    assert result["status"] == "MISMATCH"
