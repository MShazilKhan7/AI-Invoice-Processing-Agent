
from langgraph.graph import StateGraph, END

from agent.state import InvoiceWorkflowState
from agent.nodes import (
    read_document_node,
    extract_invoice_node,
    validate_invoice_node,
    verify_vendor_node,
    check_duplicate_node,
    match_purchase_order_node,
    persist_invoice_node
)

from agent.routing import route_after_duplicate_check


def build_invoice_graph():
    """Create and compile the invoice processing workflow."""

    workflow = StateGraph(InvoiceWorkflowState)

    # Register nodes
    workflow.add_node("read_document", read_document_node)
    workflow.add_node("extract_invoice", extract_invoice_node)
    workflow.add_node("validate_invoice", validate_invoice_node)
    workflow.add_node("verify_vendor", verify_vendor_node)
    workflow.add_node("check_duplicate", check_duplicate_node)
    workflow.add_node("match_purchase_order", match_purchase_order_node)
    workflow.add_node("persist_invoice", persist_invoice_node)

    # Define the normal execution sequence
    workflow.set_entry_point("read_document")

    workflow.add_edge("read_document", "extract_invoice")
    workflow.add_edge("extract_invoice", "validate_invoice")
    workflow.add_edge("validate_invoice", "verify_vendor")
    workflow.add_edge("verify_vendor", "check_duplicate")

    # Add conditional routing
    workflow.add_conditional_edges(
        "check_duplicate",
        route_after_duplicate_check,
        {
            "duplicate": END,
            "continue": "match_purchase_order"
        }
    )

    workflow.add_edge("match_purchase_order", "persist_invoice")
    workflow.add_edge("persist_invoice", END)

    return workflow.compile()
