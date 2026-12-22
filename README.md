# IntelliInvoice

**IntelliInvoice is a human-in-the-loop AI agent for accounts payable invoice processing.** It reads invoice documents, extracts key information, checks that information against business records, and routes invoices to a finance reviewer when a decision is needed.

## The problem

Accounts payable teams receive invoices in different formats, then manually enter details and check them against vendors, purchase orders, and financial rules. This work takes time and makes it easier for missing information, incorrect totals, and duplicate invoices to go unnoticed.

Automating every decision is not safe either: extracted information can be incomplete, and exceptions need human judgment.

## The solution

IntelliInvoice automates the repetitive first-pass checks and keeps a person in control of the final review. The original document stays available so reviewers can compare it with the extracted data and verification results before deciding.

## Why it is an AI agent

IntelliInvoice is more than an AI form reader or chatbot. It is a **bounded, workflow-based agent**: LangGraph coordinates a series of steps, passes shared invoice state between them, uses specialized tools to verify results, and routes the workflow based on what those tools find.

The agent does not make payments or approve invoices by itself. It prepares the case for a human reviewer.

## How the agent works

1. **Reads the document** - PyMuPDF extracts text from digital PDFs; Tesseract OCR handles scanned pages and image invoices.
2. **Extracts invoice data** - Groq AI identifies fields such as vendor, dates, totals, PO number, and line items. Pydantic checks the output structure.
3. **Runs verification tools** - deterministic checks validate financial values, look up the vendor, detect duplicates, and compare the invoice with its purchase order.
4. **Chooses a workflow route** - LangGraph stops duplicate invoices or continues to PO matching and persistence.
5. **Saves and hands off** - SQLite stores the invoice and verification results; the original document is saved separately for later review.
6. **Leaves the decision to a person** - reviewers use the workbench to inspect the PDF and results, then approve or reject eligible invoices through the approval service.

### Review statuses

- `VALIDATION_PENDING` - required automated checks passed; the invoice can enter the normal approval/rejection process.
- `REQUIRES_REVIEW` - one or more checks need investigation. The normal approval action is not available.
- `APPROVED` / `REJECTED` - a reviewer recorded a decision. Approval does not trigger payment.

AI extraction can omit or misread information. Always verify extracted values against the original invoice.

## What the app includes

- Invoice upload and processing for PDF, PNG, JPG, and JPEG files (up to 10 MB).
- Human review queue with invoice filters.
- Side-by-side review workbench with an embedded PDF viewer.
- Financial, vendor, duplicate, and purchase-order verification results.
- Approval history and audit records.
- SQLite persistence and original-document storage.

## Requirements

- Windows
- Python 3.13
- A Groq API key
- Tesseract OCR for scanned PDFs and image invoices

The OCR code expects Tesseract at:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

If installed elsewhere, update `pytesseract.pytesseract.tesseract_cmd` in `extraction/document_reader.py`.

## Setup

Open PowerShell in the project folder:

```powershell
py -3.13 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Create a `.env` file in the project root:

```text
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
```

`GROQ_MODEL` is optional; the application uses `openai/gpt-oss-20b` by default. Keep `.env` private and do not commit your API key.

## Start the app

```powershell
python -m streamlit run app.py
```

Open the URL printed by Streamlit, usually `http://localhost:8501`. Use the sidebar to select:

- **Invoice Processing** - upload and process an invoice.
- **Human Review Queue** - find invoices awaiting review.
- **Invoice Review Workbench** - compare the original document, extracted data, and automated checks.
- **Approval History** - inspect reviewer decisions and audit history.

## Add development data

The app creates the SQLite schema automatically when it starts. To add the development vendors and `PO-5001`, run:

```powershell
python -m database.seed
```

This does not clear the database, but it does replace the line items for `PO-5001` with the seed examples.

The bundled `sample_01_clean_po_match.pdf` uses `Northstar Office Supply` and `PO-DEMO-1001`. The seed script creates different vendor/PO data (`ABC Technologies` and `PO-5001`), so the clean sample needs matching Northstar and PO records in the database to pass vendor and PO checks.

## Sample invoices

Synthetic test PDFs are in `sample_invoices/`:

| File | Scenario |
| --- | --- |
| `sample_01_clean_po_match.pdf` | Clean invoice intended to match its vendor and PO |
| `sample_02_subtotal_mismatch.pdf` | Line item does not reconcile with the subtotal |
| `sample_03_vendor_tax_mismatch.pdf` | Vendor name and tax ID do not match |
| `sample_04_missing_po_fields.pdf` | Missing PO number and due date |
| `sample_05_multipage_invoice.pdf` | Two-page invoice for PDF viewer testing |

These documents use fictitious data.

## Run tests

```powershell
python -m pytest tests -q
```

The tests use temporary SQLite databases and do not modify the application database.

## Data locations

- Database: `data/invoices.db` by default.
- Original documents: `storage/invoices/` by default.

Optional `.env` settings:

```text
DATABASE_PATH=data/invoices.db
INVOICE_STORAGE_PATH=storage/invoices
```

Relative paths are resolved from the project root. Database schema changes are migrated automatically; the existing database is not recreated. Back up the database and stored documents if you need to preserve them.

## Project structure

```text
agent/           LangGraph workflow, state, and processing nodes
database/        SQLite schema, connection, and development seed data
extraction/      PDF/image reading and AI invoice extraction
schemas/         Pydantic invoice models
services/        Approval, rejection, and review-history operations
storage/         Persistent original-document storage
tools/           Financial, vendor, duplicate, and PO checks
ui/              Streamlit review queue and workbench
tests/           Automated tests
sample_invoices/ Synthetic test PDFs
app.py            Streamlit application entry point
```
