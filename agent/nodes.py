
from extraction.document_reader import process_document
from extraction.invoice_extractor import extract_invoice_data

from tools.validation_tools import validate_invoice
from tools.vendor_tools import verify_vendor

from tools.duplicate_tools import (
    calculate_file_hash,
    check_duplicate_invoice,
    save_invoice_record
)

from tools.po_tools import match_purchase_order
from storage.document_store import save_document
import json


def read_document_node(state):
    """Read uploaded PDF or image and extract its text."""

    document_result = process_document(
        state["file_bytes"],
        state["filename"]
    )

    return {
        "document_result": document_result,
        "extracted_text": document_result.extracted_text
    }


def extract_invoice_node(state):
    """Use the LLM to extract structured invoice information."""

    invoice = extract_invoice_data(
        state["extracted_text"]
    )

    return {
        "invoice": invoice
    }


def validate_invoice_node(state):
    """Run deterministic financial validation."""

    results = validate_invoice(
        state["invoice"]
    )

    return {
        "validation_results": results
    }


def verify_vendor_node(state):
    """Verify invoice vendor against the vendor database."""

    invoice = state["invoice"]

    result = verify_vendor(
        vendor_name=invoice.vendor_name,
        tax_id=invoice.vendor_tax_id
    )

    return {
        "vendor_result": result
    }


def check_duplicate_node(state):
    """Detect exact-file and business-level duplicates."""

    invoice = state["invoice"]

    file_hash = calculate_file_hash(
        state["file_bytes"]
    )

    result = check_duplicate_invoice(
        vendor_id=state["vendor_result"].get("vendor_id"),
        invoice_number=invoice.invoice_number,
        file_hash=file_hash
    )

    return {
        "file_hash": file_hash,
        "duplicate_result": result,
        "processing_status": (
            "DUPLICATE"
            if result.get("is_duplicate")
            else "PROCESSING"
        )
    }


def match_purchase_order_node(state):
    """Compare invoice against its purchase order."""

    result = match_purchase_order(
        invoice=state["invoice"],
        vendor_id=state["vendor_result"].get("vendor_id")
    )

    return {
        "po_result": result
    }


def persist_invoice_node(state):
    """Save a non-duplicate invoice and its processing status."""

    invoice = state["invoice"]

    validation_results = state["validation_results"]

    fail_count = sum(
        1
        for result in validation_results
        if result["status"] == "FAIL"
    )

    vendor_verified = (
        state["vendor_result"].get("status") == "VERIFIED"
    )

    po_matched = (
        state["po_result"].get("status") == "PASS"
    )

    if vendor_verified and fail_count == 0 and po_matched:
        processing_status = "VALIDATION_PENDING"
    else:
        processing_status = "REQUIRES_REVIEW"

    # Do not save records without an invoice number.
    if not invoice.invoice_number:
        return {
            "processing_status": "REQUIRES_REVIEW"
        }

    stored_document = save_document(
        state["file_bytes"],
        state["filename"]
    )

    invoice_id = save_invoice_record(
        vendor_id=state["vendor_result"].get("vendor_id"),
        invoice_number=invoice.invoice_number,
        invoice_date=invoice.invoice_date,
        currency=invoice.currency,
        grand_total=invoice.grand_total,
        file_hash=state["file_hash"],
        processing_status=processing_status,
        filename=stored_document["filename"],
        document_path=stored_document["document_path"],
        invoice_data_json=json.dumps(invoice.model_dump(), default=str),
        validation_results_json=json.dumps(validation_results, default=str),
        vendor_result_json=json.dumps(state["vendor_result"], default=str),
        duplicate_result_json=json.dumps(state["duplicate_result"], default=str),
        po_result_json=json.dumps(state["po_result"], default=str)
    )

    return {
        "saved_invoice_id": invoice_id,
        "processing_status": processing_status
    }


