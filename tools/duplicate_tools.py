
import hashlib
import re

from database.connection import get_connection


def calculate_file_hash(file_bytes: bytes) -> str:
    """Generate a SHA-256 hash for the uploaded file."""

    return hashlib.sha256(file_bytes).hexdigest()


def normalize_invoice_number(invoice_number: str) -> str:
    """Normalize invoice numbers for duplicate comparisons."""

    return re.sub(
        r"[^a-zA-Z0-9]",
        "",
        invoice_number
    ).upper()


def check_duplicate_invoice(
    vendor_id: int | None,
    invoice_number: str | None,
    file_hash: str | None
) -> dict:

    if not file_hash and (
        vendor_id is None or not invoice_number
    ):

        return {
            "is_duplicate": False,
            "duplicate_type": None,
            "status": "INCOMPLETE",
            "message": (
                "Insufficient information to check "
                "for duplicates."
            )
        }

    with get_connection() as connection:

        # First check for an exact file duplicate.
        if file_hash:

            existing_file = connection.execute(
                """
                SELECT invoice_id, invoice_number, vendor_id
                FROM invoices
                WHERE file_hash = ?
                LIMIT 1
                """,
                (file_hash,)
            ).fetchone()

            if existing_file:

                return {
                    "is_duplicate": True,
                    "duplicate_type": "EXACT_FILE",
                    "existing_invoice_id": existing_file["invoice_id"],
                    "message": "An identical invoice file already exists."
                }

        # Then check for a business duplicate.
        if vendor_id is not None and invoice_number:

            normalized_number = normalize_invoice_number(
                invoice_number
            )

            existing_invoices = connection.execute(
                """
                SELECT invoice_id, invoice_number
                FROM invoices
                WHERE vendor_id = ?
                """,
                (vendor_id,)
            ).fetchall()

            for existing in existing_invoices:

                existing_number = normalize_invoice_number(
                    existing["invoice_number"]
                )

                if existing_number == normalized_number:

                    return {
                        "is_duplicate": True,
                        "duplicate_type": "BUSINESS_DUPLICATE",
                        "existing_invoice_id": existing["invoice_id"],
                        "message": (
                            "This vendor has already submitted "
                            "an invoice with the same invoice number."
                        )
                    }

    return {
        "is_duplicate": False,
        "duplicate_type": None,
        "message": "No duplicate invoice was found."
    }


def save_invoice_record(
    vendor_id: int | None,
    invoice_number: str,
    invoice_date: str | None,
    currency: str | None,
    grand_total: str | None,
    file_hash: str,
    processing_status: str = "RECEIVED",
    filename: str | None = None,
    document_path: str | None = None,
    invoice_data_json: str | None = None,
    validation_results_json: str | None = None,
    vendor_result_json: str | None = None,
    duplicate_result_json: str | None = None,
    po_result_json: str | None = None,
) -> int:

    with get_connection() as connection:

        cursor = connection.execute(
            """
            INSERT INTO invoices (
                vendor_id,
                invoice_number,
                invoice_date,
                currency,
                grand_total,
                file_hash,
                processing_status,
                filename,
                document_path,
                invoice_data_json,
                validation_results_json,
                vendor_result_json,
                duplicate_result_json,
                po_result_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                vendor_id,
                invoice_number,
                invoice_date,
                currency,
                grand_total,
                file_hash,
                processing_status,
                filename,
                document_path,
                invoice_data_json,
                validation_results_json,
                vendor_result_json,
                duplicate_result_json,
                po_result_json
            )
        )

        return cursor.lastrowid
