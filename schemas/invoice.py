
from pydantic import BaseModel, Field


class InvoiceLineItem(BaseModel):
    description: str = Field(
        description="Description of the product or service"
    )
    quantity: str | None = None
    unit_price: str | None = None
    line_total: str | None = None


class BillToDetails(BaseModel):
    name: str | None = None
    address: str | None = None


class InvoiceData(BaseModel):
    vendor_name: str | None = None
    vendor_tax_id: str | None = None
    invoice_number: str | None = None
    invoice_date: str | None = None
    due_date: str | None = None
    purchase_order_number: str | None = None
    currency: str | None = None
    subtotal: str | None = None
    tax_amount: str | None = None
    discount_amount: str | None = None
    grand_total: str | None = None

    # Supports either a simple string or structured billing details
    bill_to: str | BillToDetails | None = None

    line_items: list[InvoiceLineItem] = Field(default_factory=list)
