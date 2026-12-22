import os
import uuid
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STORAGE_ROOT = PROJECT_ROOT / "storage" / "invoices"
MAX_DOCUMENT_SIZE = 10 * 1024 * 1024
SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}


class DocumentStorageError(Exception):
    pass


def get_storage_root() -> Path:
    configured = os.getenv("INVOICE_STORAGE_PATH")
    root = Path(configured) if configured else DEFAULT_STORAGE_ROOT
    if not root.is_absolute():
        root = PROJECT_ROOT / root
    return root.resolve()


def validate_document(file_bytes: bytes, filename: str) -> str:
    if not file_bytes:
        raise DocumentStorageError("The uploaded file is empty.")
    if len(file_bytes) > MAX_DOCUMENT_SIZE:
        raise DocumentStorageError("File size exceeds the 10 MB limit.")
    if not filename or "." not in filename:
        raise DocumentStorageError("The document filename is invalid.")

    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise DocumentStorageError("Unsupported file format.")
    return ".jpg" if suffix == ".jpeg" else suffix


def save_document(file_bytes: bytes, filename: str) -> dict:
    suffix = validate_document(file_bytes, filename)
    storage_root = get_storage_root()
    storage_root.mkdir(parents=True, exist_ok=True)

    relative_path = Path(f"invoice_{uuid.uuid4().hex}{suffix}")
    absolute_path = storage_root / relative_path

    absolute_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        absolute_path.write_bytes(file_bytes)
    except OSError as error:
        raise DocumentStorageError(f"Could not store the uploaded document: {error}") from error

    return {
        "document_path": str(relative_path).replace("\\", "/"),
        "filename": Path(filename).name,
        "size": len(file_bytes),
    }


def retrieve_document(relative_path: str) -> bytes:
    if not relative_path:
        raise DocumentStorageError("No document path is stored for this invoice.")

    storage_root = get_storage_root()
    candidate = (storage_root / relative_path).resolve()
    try:
        candidate.relative_to(storage_root)
    except ValueError as error:
        raise DocumentStorageError("Invalid document path.") from error

    if not candidate.is_file():
        raise DocumentStorageError("The original document is missing.")
    return candidate.read_bytes()
