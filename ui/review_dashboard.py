import json
from pathlib import Path

import pandas as pd
import streamlit as st

from services.approval_service import (
    ApprovalError,
    approve_invoice,
    reject_invoice,
    get_review_queue,
    get_invoice_detail,
    get_approval_history,
    get_invoice_audit_history,
    get_invoice_status_counts,
)
from storage.document_store import retrieve_document, DocumentStorageError


def parse_json(value):
    if not value:
        return {}
    if isinstance(value, dict):
        return value
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return {}


def value_or_dash(value):
    if value is None or value == "":
        return "—"
    if isinstance(value, (dict, list)):
        return value
    return str(value)


def status_badge(status):
    colors = {
        "PASS": ("#DCFCE7", "#166534"),
        "VERIFIED": ("#DCFCE7", "#166534"),
        "APPROVED": ("#DCFCE7", "#166534"),
        "FAIL": ("#FEE2E2", "#991B1B"),
        "BLOCKED": ("#FEE2E2", "#991B1B"),
        "WARNING": ("#FEF3C7", "#92400E"),
        "NOT_CHECKED": ("#E5E7EB", "#374151"),
        "REQUIRES_REVIEW": ("#FEF3C7", "#92400E"),
        "VALIDATION_PENDING": ("#DBEAFE", "#1E40AF"),
        "UNKNOWN": ("#E5E7EB", "#374151"),
        "INACTIVE": ("#E5E7EB", "#374151"),
        "REJECTED": ("#FEE2E2", "#991B1B"),
    }
    background, foreground = colors.get(status, ("#E5E7EB", "#374151"))
    return (
        f'<span style="background:{background};color:{foreground};'
        f'padding:4px 8px;border-radius:999px;font-size:12px;font-weight:700">'
        f'{status}</span>'
    )


def render_queue():
    st.title("Human Review Queue")
    st.caption("Database-backed invoices awaiting human review")

    try:
        invoices = get_review_queue()
        counts = get_invoice_status_counts()
    except Exception as error:
        st.error(f"Could not load review queue: {error}")
        return

    m1, m2, m3, m4, m5 = st.columns(5)
    awaiting = len(invoices)
    m1.metric("Awaiting Review", awaiting)
    m2.metric("Ready for Approval", sum(i["processing_status"] == "VALIDATION_PENDING" for i in invoices))
    m3.metric("Requires Investigation", sum(i["processing_status"] == "REQUIRES_REVIEW" for i in invoices))
    m4.metric("Approved", counts.get("APPROVED", 0))
    m5.metric("Rejected", counts.get("REJECTED", 0))

    if not invoices:
        st.info("There are no invoices awaiting review.")
        return

    f1, f2, f3, f4 = st.columns([1.2, 1.2, 1.5, 1.5])
    status_filter = f1.selectbox("Processing status", ["ALL", "VALIDATION_PENDING", "REQUIRES_REVIEW"])
    vendors = sorted({i["vendor_name"] for i in invoices if i.get("vendor_name")})
    vendor_filter = f2.selectbox("Vendor", ["ALL"] + vendors)
    invoice_search = f3.text_input("Invoice number")

    dates = [i["invoice_date"] for i in invoices if i.get("invoice_date")]
    date_filter = f4.date_input("Invoice date range", value=None)

    filtered = []
    for invoice in invoices:
        if status_filter != "ALL" and invoice["processing_status"] != status_filter:
            continue
        if vendor_filter != "ALL" and invoice.get("vendor_name") != vendor_filter:
            continue
        if invoice_search and invoice_search.lower() not in str(invoice["invoice_number"] or "").lower():
            continue
        if date_filter:
            try:
                if str(invoice.get("invoice_date")) != date_filter.isoformat():
                    continue
            except AttributeError:
                pass
        filtered.append(invoice)

    if not filtered:
        st.info("No invoices match the selected filters.")
        return

    df = pd.DataFrame([{
        "Invoice ID": i["invoice_id"],
        "Invoice Number": value_or_dash(i["invoice_number"]),
        "Vendor Name": value_or_dash(i["vendor_name"]),
        "Invoice Date": value_or_dash(i["invoice_date"]),
        "Currency": value_or_dash(i["currency"]),
        "Grand Total": value_or_dash(i["grand_total"]),
        "PO Number": value_or_dash(i["purchase_order_number"]),
        "Processing Status": i["processing_status"],
        "Received Date": i["created_at"],
    } for i in filtered])
    st.dataframe(df, use_container_width=True, hide_index=True)

    labels = {
        i["invoice_id"]: f"#{i['invoice_id']} — {i['invoice_number'] or 'No invoice number'} — {i['vendor_name'] or 'Unknown vendor'}"
        for i in filtered
    }
    selected_id = st.selectbox("Select invoice", list(labels), format_func=lambda invoice_id: labels[invoice_id])
    if st.button("Open Review Workbench", type="primary"):
        st.session_state["selected_invoice_id"] = selected_id
        st.session_state["current_section"] = "Invoice Review Workbench"
        st.rerun()


def render_document(invoice):
    st.subheader("Original Document")
    filename = invoice.get("filename") or "Unavailable"
    st.caption(filename)

    path = invoice.get("document_path")
    if not path:
        st.warning("No original document path is stored for this invoice.")
        return

    try:
        file_bytes = retrieve_document(path)
    except DocumentStorageError as error:
        st.error(str(error))
        return
    except Exception as error:
        st.error(f"Could not retrieve the original document: {error}")
        return

    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf" or path.lower().endswith(".pdf"):
        st.pdf(
            file_bytes,
            height=760,
            key=f"invoice_pdf_{invoice['invoice_id']}",
            alt=f"Original invoice document: {filename}",
        )
    else:
        st.image(file_bytes, use_container_width=True)

    st.download_button(
        "Download original",
        data=file_bytes,
        file_name=filename,
        mime="application/pdf" if suffix == ".pdf" else "application/octet-stream",
        use_container_width=True,
    )


def render_extracted(invoice_data):
    st.subheader("Extracted Invoice Information")
    bill_to = invoice_data.get("bill_to")
    if isinstance(bill_to, dict):
        bill_name = bill_to.get("name")
        bill_address = bill_to.get("address")
    else:
        bill_name = bill_to
        bill_address = None

    with st.expander("Vendor Information", expanded=True):
        c1, c2 = st.columns(2)
        c1.write("**Vendor Name**")
        c1.write(value_or_dash(invoice_data.get("vendor_name")))
        c2.write("**Vendor Tax ID**")
        c2.write(value_or_dash(invoice_data.get("vendor_tax_id")))

    with st.expander("Invoice Information", expanded=True):
        fields = [
            ("Invoice Number", "invoice_number"),
            ("Invoice Date", "invoice_date"),
            ("Due Date", "due_date"),
            ("Purchase Order Number", "purchase_order_number"),
            ("Currency", "currency"),
        ]
        for index in range(0, len(fields), 2):
            cols = st.columns(2)
            for col, (label, key) in zip(cols, fields[index:index + 2]):
                col.write(f"**{label}**")
                col.write(value_or_dash(invoice_data.get(key)))

    with st.expander("Financial Information", expanded=True):
        fields = [
            ("Subtotal", "subtotal"), ("Tax Amount", "tax_amount"),
            ("Discount Amount", "discount_amount"), ("Grand Total", "grand_total"),
        ]
        cols = st.columns(2)
        for index, (label, key) in enumerate(fields):
            cols[index % 2].write(f"**{label}**")
            cols[index % 2].write(value_or_dash(invoice_data.get(key)))

    with st.expander("Bill To"):
        st.write("**Customer Name**")
        st.write(value_or_dash(bill_name))
        st.write("**Address**")
        st.write(value_or_dash(bill_address))

    with st.expander("Invoice Line Items", expanded=True):
        items = invoice_data.get("line_items") or []
        if items:
            st.dataframe(pd.DataFrame([{
                "Description": i.get("description"),
                "Quantity": i.get("quantity"),
                "Unit Price": i.get("unit_price"),
                "Line Total": i.get("line_total"),
            } for i in items]), use_container_width=True, hide_index=True)
        else:
            st.caption("No line items were extracted.")


def render_verification(invoice):
    st.subheader("Automated Verification")

    validation = parse_json(invoice.get("validation_results_json"))
    if isinstance(validation, dict):
        validation = validation.get("checks", [])
    if isinstance(validation, list):
        with st.expander("Financial Validation", expanded=True):
            if validation:
                for check in validation:
                    status = str(check.get("status", "NOT_CHECKED")).upper()
                    cols = st.columns([1, 2.5])
                    cols[0].markdown(status_badge(status), unsafe_allow_html=True)
                    cols[1].write(f"**{check.get('check_name', 'Check')}** — {check.get('message', '')}")
            else:
                st.caption("No financial validation results were stored.")

    vendor = parse_json(invoice.get("vendor_result_json"))
    with st.expander("Vendor Verification", expanded=True):
        status = str(vendor.get("status", "NOT_CHECKED")).upper()
        st.markdown(status_badge(status), unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        c1.write("**Registered vendor**")
        c1.write(value_or_dash(vendor.get("vendor_name") or invoice.get("registered_vendor_name")))
        c2.write("**Tax ID match**")
        c2.write("Matched" if vendor.get("match_method") == "TAX_ID" else value_or_dash(vendor.get("match_method")))
        st.write("**Database status**")
        st.write(value_or_dash(status))
        st.write("**Explanation**")
        st.write(value_or_dash(vendor.get("message")))

    duplicate = parse_json(invoice.get("duplicate_result_json"))
    with st.expander("Duplicate Detection", expanded=True):
        if duplicate:
            duplicate_status = "DUPLICATE FOUND" if duplicate.get("is_duplicate") else "NO DUPLICATE"
            st.markdown(status_badge("FAIL" if duplicate.get("is_duplicate") else "PASS"), unsafe_allow_html=True)
            st.write(f"**Result:** {duplicate_status}")
            st.write("**Duplicate type:**", value_or_dash(duplicate.get("duplicate_type")))
            st.write("**Explanation:**", value_or_dash(duplicate.get("message")))
            if duplicate.get("existing_invoice_id"):
                st.write("**Existing invoice reference:**", duplicate["existing_invoice_id"])
        else:
            st.caption("No duplicate detection result was stored.")

    po = parse_json(invoice.get("po_result_json"))
    with st.expander("Purchase Order Matching", expanded=True):
        invoice_data = parse_json(invoice.get("invoice_data_json"))
        c1, c2 = st.columns(2)
        c1.write("**PO Number**")
        c1.write(value_or_dash(invoice_data.get("purchase_order_number")))
        c2.write("**PO Status**")
        c2.write(value_or_dash(po.get("status")))
        if po.get("checks"):
            for check in po["checks"]:
                status = str(check.get("status", "NOT_CHECKED")).upper()
                row = st.columns([1, 2.5])
                row[0].markdown(status_badge(status), unsafe_allow_html=True)
                row[1].write(f"**{check.get('check_name', 'Check')}** — {check.get('message', '')}")
        else:
            st.caption("No purchase order matching result was stored.")


def render_decision(invoice):
    st.subheader("Human Decision")
    status = invoice["processing_status"]
    st.markdown(status_badge(status), unsafe_allow_html=True)

    reviewer = st.text_input("Reviewer identity", key=f"reviewer_{invoice['invoice_id']}")

    if status == "REQUIRES_REVIEW":
        st.warning("This invoice requires investigation. The normal approval action is disabled.")
        return
    if status != "VALIDATION_PENDING":
        st.info(f"This invoice is already {status}.")
        return

    c1, c2 = st.columns(2)
    reason = c2.text_area("Rejection reason", key=f"reason_{invoice['invoice_id']}")
    confirm = c1.checkbox("I confirm this human review decision.", key=f"confirm_{invoice['invoice_id']}")

    b1, b2 = c1.columns(2)
    if b1.button("Approve Invoice", type="primary", disabled=not confirm):
        try:
            approve_invoice(invoice["invoice_id"], reviewer)
            st.success("Invoice approved successfully.")
            st.session_state.pop("selected_invoice_id", None)
            st.rerun()
        except ApprovalError as error:
            st.error(str(error))

    if b2.button("Reject Invoice", disabled=not confirm):
        try:
            reject_invoice(invoice["invoice_id"], reviewer, reason)
            st.success("Invoice rejected successfully.")
            st.session_state.pop("selected_invoice_id", None)
            st.rerun()
        except ApprovalError as error:
            st.error(str(error))


def render_workbench():
    invoice_id = st.session_state.get("selected_invoice_id")
    if invoice_id is None:
        st.title("Invoice Review Workbench")
        st.info("Select an invoice from the Human Review Queue to open the workbench.")
        return

    try:
        invoice = get_invoice_detail(invoice_id)
    except Exception as error:
        st.error(f"Could not load invoice: {error}")
        return
    if not invoice:
        st.error("Invoice was not found.")
        return

    st.title(f"Invoice Review — #{invoice['invoice_id']}")
    st.caption(f"{invoice.get('filename') or 'Original document unavailable'}")

    left, right = st.columns([1.05, 0.95], gap="large")
    with left:
        render_document(invoice)
    with right:
        invoice_data = parse_json(invoice.get("invoice_data_json"))
        render_extracted(invoice_data)
        render_verification(invoice)

    st.divider()
    render_decision(invoice)


def render_history():
    st.title("Approval History")
    history = get_approval_history()
    if not history:
        st.info("No approval decisions have been recorded.")
        return

    df = pd.DataFrame([{
        "Invoice ID": r["invoice_id"],
        "Invoice Number": r["invoice_number"],
        "Reviewer": r["reviewer"],
        "Decision": r["decision"],
        "Reason": r["reason"] or "—",
        "Decision timestamp": r["created_at"],
    } for r in history])
    st.dataframe(df, use_container_width=True, hide_index=True)

    invoice_ids = sorted({r["invoice_id"] for r in history})
    selected = st.selectbox("Inspect audit history", invoice_ids)
    audit = get_invoice_audit_history(selected)
    if audit:
        st.dataframe(pd.DataFrame(audit), use_container_width=True, hide_index=True)
    else:
        st.caption("No audit events found.")


def render_review_dashboard():
    section = st.session_state.get("current_section", "Human Review Queue")
    if section == "Human Review Queue":
        render_queue()
    elif section == "Invoice Review Workbench":
        render_workbench()
    elif section == "Approval History":
        render_history()
