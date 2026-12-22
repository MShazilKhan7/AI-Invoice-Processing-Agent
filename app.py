
import streamlit as st
from extraction.document_reader import (
    process_document,
    DocumentProcessingError
)
from extraction.invoice_extractor import (
    extract_invoice_data,
    InvoiceExtractionError
)           
from tools.validation_tools import validate_invoice
from database.connection import initialize_database
from tools.vendor_tools import verify_vendor
from tools.duplicate_tools import (
    calculate_file_hash,
    check_duplicate_invoice,
    save_invoice_record
)
from agent.graph import build_invoice_graph
from ui.review_dashboard import render_review_dashboard
invoice_graph = build_invoice_graph()

# --------------------------------------------------
# 1. Application Configuration
# --------------------------------------------------

st.set_page_config(
    page_title="IntelliInvoice",
    page_icon="📄",
    layout="wide"
)

st.title("📄 IntelliInvoice")

st.subheader("AI-Powered Invoice Processing Agent")


# --------------------------------------------------
# 2. Initialize Database
# --------------------------------------------------

try:
    initialize_database()

except Exception as error:
    st.error(f"Database initialization failed: {error}")
    st.stop()

with st.sidebar:
    st.markdown("### IntelliInvoice")
    if "current_section" not in st.session_state:
        st.session_state["current_section"] = "Invoice Processing"
    section = st.radio(
        "Navigation",
        ["Invoice Processing", "Human Review Queue", "Invoice Review Workbench", "Approval History"],
        index=["Invoice Processing", "Human Review Queue", "Invoice Review Workbench", "Approval History"].index(
            st.session_state.get("current_section", "Invoice Processing")
        ),
    )
    if section != st.session_state.get("current_section"):
        st.session_state["current_section"] = section

if st.session_state.get("current_section") not in (None, "Invoice Processing"):
    if st.session_state["current_section"] == "Human Review Queue":
        render_review_dashboard()
    elif st.session_state["current_section"] == "Invoice Review Workbench":
        render_review_dashboard()
    else:
        render_review_dashboard()
    st.stop()


# --------------------------------------------------
# 3. Invoice Upload
# --------------------------------------------------

uploaded_file = st.file_uploader(
    "Upload an invoice",
    type=["pdf", "png", "jpg", "jpeg"]
)


# --------------------------------------------------
# 4. Process Invoice
# --------------------------------------------------

if uploaded_file is not None:

    st.write("**Uploaded file:**", uploaded_file.name)

   
if st.button("Process Invoice", type="primary"):

    try:
        if uploaded_file is None:
            raise ValueError("Upload an invoice before processing.")
        # Ensure database tables exist.
        initialize_database()

        with st.spinner("IntelliInvoice agent is processing..."):

            result = invoice_graph.invoke({
                "filename": uploaded_file.name,
                "file_bytes": uploaded_file.getvalue()
            })
        with st.expander("Extraction Debugging", expanded=True):

            st.subheader("1. Raw extracted document text")

            st.text_area(
                "Document text",
                value=result.get("extracted_text", ""),
                height=300
            )

            st.subheader("2. AI extracted invoice data")

            st.json(result["invoice"].model_dump())
        # Retrieve workflow outputs.
        document_result = result["document_result"]
        invoice = result["invoice"]

        st.success("Invoice workflow completed!")

        # Document information
        st.subheader("Document Processing")

        st.write("Filename:", uploaded_file.name)
        st.write("Extraction Method:", document_result.extraction_method)
        st.write("Pages:", document_result.page_count)

        with st.expander("View extracted document text"):
            st.text(result["extracted_text"])

        # Extracted invoice information
        st.subheader("Extracted Invoice Information")

        st.json(invoice.model_dump())

        # Line items
        st.subheader("Invoice Line Items")

        import pandas as pd

        if invoice.line_items:
            line_items = [
                item.model_dump()
                for item in invoice.line_items
            ]

            st.dataframe(
                pd.DataFrame(line_items),
                use_container_width=True
            )

        # Financial validation
        st.subheader("Financial Validation")

        validation_results = result["validation_results"]

        for check in validation_results:
            if check["status"] == "PASS":
                st.success(
                    f"{check['check_name']}: {check['message']}"
                )
            elif check["status"] == "FAIL":
                st.error(
                    f"{check['check_name']}: {check['message']}"
                )
            else:
                st.warning(
                    f"{check['check_name']}: {check['message']}"
                )

        # Vendor verification
        st.subheader("Vendor Verification")

        st.json(result["vendor_result"])

        # Duplicate detection
        st.subheader("Duplicate Detection")

        duplicate_result = result["duplicate_result"]
        st.json(duplicate_result)

        if duplicate_result.get("is_duplicate"):

            st.error(
                "Duplicate invoice detected. "
                "Further processing was stopped."
            )

        else:

            # PO matching
            st.subheader("Purchase Order Matching")

            po_result = result["po_result"]

            for check in po_result["checks"]:

                if check["status"] == "PASS":
                    st.success(
                        f"{check['check_name']}: {check['message']}"
                    )
                elif check["status"] == "FAIL":
                    st.error(
                        f"{check['check_name']}: {check['message']}"
                    )
                else:
                    st.warning(
                        f"{check['check_name']}: {check['message']}"
                    )

            # Final processing status
            st.subheader("Final Processing Status")

            status = result["processing_status"]

            if status == "VALIDATION_PENDING":
                st.success(
                    "Invoice passed the automated checks "
                    "and is ready for the next approval stage."
                )

            else:
                st.warning(
                    "Invoice requires human review."
                )

            st.write("Processing Status:", status)

            if result.get("saved_invoice_id"):
                st.write(
                    "Database Invoice ID:",
                    result["saved_invoice_id"]
                )

        # Complete workflow state summary
        with st.expander("View workflow execution summary"):
            st.json({
                "processing_status": result.get("processing_status"),
                "vendor_result": result.get("vendor_result"),
                "duplicate_result": result.get("duplicate_result"),
                "po_result": result.get("po_result"),
                "saved_invoice_id": result.get("saved_invoice_id")
            })

    except Exception as e:
        st.error(f"Invoice processing failed: {str(e)}")