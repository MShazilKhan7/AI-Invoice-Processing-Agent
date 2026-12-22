
from typing import TypedDict, Any


class InvoiceWorkflowState(TypedDict, total=False):
    # Uploaded document
    filename: str
    file_bytes: bytes

    # Document processing
    document_result: Any
    extracted_text: str

    # AI extraction
    invoice: Any

    # Verification results
    validation_results: list
    vendor_result: dict
    duplicate_result: dict
    po_result: dict

    # Additional processing information
    file_hash: str
    document_path: str
    processing_status: str
    saved_invoice_id: int
    error_message: str
