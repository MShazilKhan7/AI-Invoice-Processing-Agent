import pytest

from storage import document_store
from storage.document_store import (
    DocumentStorageError,
    retrieve_document,
    save_document,
)


@pytest.fixture
def storage_root(tmp_path, monkeypatch):
    root = tmp_path / "storage" / "invoices"
    monkeypatch.setenv("INVOICE_STORAGE_PATH", str(root))
    return root


def test_save_and_retrieve_pdf(storage_root):
    pdf_bytes = b"%PDF-1.4 test"
    stored = save_document(pdf_bytes, "supplier_invoice.pdf")

    assert stored["filename"] == "supplier_invoice.pdf"
    assert stored["document_path"].endswith(".pdf")
    assert retrieve_document(stored["document_path"]) == pdf_bytes


def test_missing_document(storage_root):
    with pytest.raises(DocumentStorageError, match="missing"):
        retrieve_document("missing.pdf")


def test_reject_unsupported_type(storage_root):
    with pytest.raises(DocumentStorageError, match="Unsupported"):
        save_document(b"not a document", "invoice.txt")


def test_reject_invalid_path(storage_root):
    with pytest.raises(DocumentStorageError, match="Invalid document path"):
        retrieve_document("../outside.pdf")
