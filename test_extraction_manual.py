
from extraction.invoice_extractor import extract_invoice_data
from schemas.invoice import InvoiceData

sample_text = """
ABC TECHNOLOGIES
Technology Products & Services
INVOICE
Tax ID: TAX-1001

Invoice Number: INV-TEST-2001
Invoice Date: 2026-12-01
Due Date: 2026-12-31

BILL TO
Example Customer
500 Congress Avenue, Austin, TX 78702, USA

Purchase Order Number
PO-5001

Currency
USD

Description: Laptop
Quantity: 2
Unit Price: 400.00
Line Total: 800.00

Description: Keyboard
Quantity: 2
Unit Price: 100.00
Line Total: 200.00

Subtotal: 1,000.00
Tax Amount: 0.00
Discount Amount: 0.00
Grand Total: 1,000.00
"""

invoice = extract_invoice_data(sample_text)

print(invoice.model_dump_json(indent=2))

assert invoice.vendor_name is not None
assert invoice.vendor_tax_id == "TAX-1001"
assert invoice.purchase_order_number == "PO-5001"
assert invoice.invoice_number == "INV-TEST-2001"

print("\nAll extraction assertions passed!")
