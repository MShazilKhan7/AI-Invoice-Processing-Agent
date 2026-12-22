
import re

from database.connection import get_connection


def normalize_vendor_name(name: str) -> str:
    """Normalize vendor names for consistent comparisons."""

    name = name.lower().strip()
    name = re.sub(r"[^\w\s]", "", name)
    name = re.sub(r"\s+", " ", name)

    return name


def verify_vendor(
    vendor_name: str | None,
    tax_id: str | None
) -> dict:

    if not vendor_name or not vendor_name.strip():

        return {
            "status": "UNKNOWN",
            "vendor_id": None,
            "vendor_name": None,
            "message": "Vendor name is missing."
        }

    with get_connection() as connection:
        tax_vendor = None
        name_vendor = None

        if tax_id and tax_id.strip():
            tax_vendor = connection.execute(
                """
                SELECT *
                FROM vendors
                WHERE LOWER(TRIM(tax_id)) = LOWER(TRIM(?))
                """,
                (tax_id.strip(),)
            ).fetchone()

        candidates = connection.execute("SELECT * FROM vendors").fetchall()
        matching_candidates = [
            candidate
            for candidate in candidates
            if normalize_vendor_name(candidate["vendor_name"])
            == normalize_vendor_name(vendor_name)
        ]

        if len(matching_candidates) > 1:
            return {
                "status": "AMBIGUOUS",
                "vendor_id": None,
                "vendor_name": vendor_name,
                "message": "Multiple vendor records match this name."
            }
        if matching_candidates:
            name_vendor = matching_candidates[0]

        if tax_id and tax_id.strip():
            if tax_vendor is None or name_vendor is None:
                return {
                    "status": "MISMATCH",
                    "vendor_id": None,
                    "vendor_name": vendor_name,
                    "match_method": "TAX_ID_OR_NAME",
                    "message": "Vendor name and tax ID do not identify the same registered vendor.",
                }
            if tax_vendor["vendor_id"] != name_vendor["vendor_id"]:
                return {
                    "status": "MISMATCH",
                    "vendor_id": None,
                    "vendor_name": vendor_name,
                    "match_method": "TAX_ID_OR_NAME",
                    "message": "Vendor name and tax ID do not identify the same registered vendor.",
                }
            vendor = tax_vendor
            match_method = "TAX_ID"
        else:
            if name_vendor is None:
                return {
                    "status": "UNKNOWN",
                    "vendor_id": None,
                    "vendor_name": vendor_name,
                    "message": "Vendor is not registered.",
                }
            vendor = name_vendor
            match_method = "VENDOR_NAME"

        if vendor["status"] == "INACTIVE":

            status = "INACTIVE"
            message = "Vendor is registered but inactive."

        elif vendor["status"] == "BLOCKED":

            status = "BLOCKED"
            message = "Vendor is blocked and requires review."

        else:

            status = "VERIFIED"
            message = "Vendor is registered and active."

        return {
            "status": status,
            "vendor_id": vendor["vendor_id"],
            "vendor_name": vendor["vendor_name"],
            "match_method": match_method,
            "message": message
        }
