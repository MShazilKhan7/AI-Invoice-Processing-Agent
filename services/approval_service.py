
import json

from database.connection import get_connection


class ApprovalError(Exception):
    """Raised when an invoice approval or rejection cannot be completed."""


def _record_decision(invoice_id, reviewer, decision, reason=None):
    """
    Record an approval/rejection decision.

    Only invoices with VALIDATION_PENDING status
    can use the normal review process.
    """

    if not reviewer or not reviewer.strip():
        raise ApprovalError("Reviewer identity is required.")

    reviewer = reviewer.strip()

    if decision not in ("APPROVED", "REJECTED"):
        raise ApprovalError("Invalid review decision.")

    if decision == "REJECTED" and (
        not reason or not reason.strip()
    ):
        raise ApprovalError("A rejection reason is required.")

    reason = reason.strip() if reason else None

    connection = get_connection()

    try:
        with connection:
            # Retrieve the invoice.
            invoice = connection.execute(
                """
                SELECT invoice_id, processing_status
                FROM invoices
                WHERE invoice_id = ?
                """,
                (invoice_id,)
            ).fetchone()

            if invoice is None:
                raise ApprovalError(
                    f"Invoice {invoice_id} was not found."
                )

            current_status = invoice["processing_status"]

            # Prevent approval of invoices requiring investigation.
            if current_status != "VALIDATION_PENDING":
                raise ApprovalError(
                    f"Invoice cannot be reviewed through the "
                    f"normal approval process. Current status: "
                    f"{current_status}"
                )

            new_status = decision

            # Update invoice status using a conditional update.
            cursor = connection.execute(
                """
                UPDATE invoices
                SET processing_status = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE invoice_id = ?
                  AND processing_status = 'VALIDATION_PENDING'
                """,
                (new_status, invoice_id)
            )

            if cursor.rowcount != 1:
                raise ApprovalError(
                    "Invoice status changed during review. "
                    "Please refresh and try again."
                )

            # Save the review decision.
            connection.execute(
                """
                INSERT INTO invoice_reviews (
                    invoice_id,
                    decision,
                    reviewer,
                    reason
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    invoice_id,
                    decision,
                    reviewer,
                    reason
                )
            )

            # Save the audit event.
            audit_details = {
                "previous_status": current_status,
                "new_status": new_status,
                "reviewer": reviewer,
                "reason": reason
            }

            connection.execute(
                """
                INSERT INTO invoice_audit_logs (
                    invoice_id,
                    event_type,
                    actor,
                    details_json
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    invoice_id,
                    f"INVOICE_{decision}",
                    reviewer,
                    json.dumps(audit_details)
                )
            )

        return {
            "success": True,
            "invoice_id": invoice_id,
            "decision": decision,
            "reviewer": reviewer,
            "message": (
                f"Invoice {invoice_id} was successfully "
                f"{decision.lower()}."
            )
        }

    except ApprovalError:
        raise

    except Exception as error:
        raise ApprovalError(
            f"Could not complete invoice review: {error}"
        ) from error

    finally:
        connection.close()


def approve_invoice(invoice_id, reviewer):
    """Approve an invoice that passed automated validation."""

    return _record_decision(
        invoice_id=invoice_id,
        reviewer=reviewer,
        decision="APPROVED"
    )


def reject_invoice(invoice_id, reviewer, reason):
    """Reject an invoice and record the mandatory reason."""

    return _record_decision(
        invoice_id=invoice_id,
        reviewer=reviewer,
        decision="REJECTED",
        reason=reason
    )


def get_review_queue():
    """
    Retrieve invoices awaiting human review.

    Includes VALIDATION_PENDING and REQUIRES_REVIEW.
    """

    connection = get_connection()

    try:
        rows = connection.execute(
            """
            SELECT
                invoice_id,
                i.vendor_id,
                filename,
                document_path,
                invoice_number,
                invoice_date,
                currency,
                grand_total,
                i.processing_status,
                i.created_at,
                v.vendor_name,
                i.invoice_data_json
            FROM invoices i
            LEFT JOIN vendors v ON v.vendor_id = i.vendor_id
            WHERE i.processing_status IN (
                'VALIDATION_PENDING',
                'REQUIRES_REVIEW'
            )
            ORDER BY i.created_at DESC
            """
        ).fetchall()

        records = []
        for row in rows:
            record = dict(row)
            po_number = None
            if record.get("invoice_data_json"):
                try:
                    po_number = json.loads(record["invoice_data_json"]).get("purchase_order_number")
                except json.JSONDecodeError:
                    pass
            record["purchase_order_number"] = po_number
            records.append(record)
        return records

    finally:
        connection.close()


def get_invoice_detail(invoice_id):
    connection = get_connection()
    try:
        row = connection.execute(
            """
            SELECT i.*, v.vendor_name AS registered_vendor_name
            FROM invoices i
            LEFT JOIN vendors v ON v.vendor_id = i.vendor_id
            WHERE i.invoice_id = ?
            """,
            (invoice_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


def get_approval_history():
    connection = get_connection()
    try:
        rows = connection.execute(
            """
            SELECT r.review_id, r.invoice_id, i.invoice_number, r.reviewer,
                   r.decision, r.reason, r.created_at
            FROM invoice_reviews r
            JOIN invoices i ON i.invoice_id = r.invoice_id
            ORDER BY r.created_at DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def get_invoice_audit_history(invoice_id):
    connection = get_connection()
    try:
        rows = connection.execute(
            """
            SELECT audit_id, event_type, actor, details_json, created_at
            FROM invoice_audit_logs
            WHERE invoice_id = ?
            ORDER BY created_at DESC
            """,
            (invoice_id,)
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def get_invoice_status_counts():
    connection = get_connection()
    try:
        rows = connection.execute(
            """
            SELECT processing_status, COUNT(*) AS count
            FROM invoices
            GROUP BY processing_status
            """
        ).fetchall()
        counts = {row["processing_status"]: row["count"] for row in rows}
        return counts
    finally:
        connection.close()
