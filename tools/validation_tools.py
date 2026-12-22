from decimal import Decimal, InvalidOperation
from datetime import date
import re
from typing import Optional
from schemas.invoice import InvoiceData

 
class ValidationResult:
    def __init__(
        self,
        check_name: str,
        status: str,
        message: str
    ):
        self.check_name = check_name
        self.status = status
        self.message = message

    def to_dict(self):
        return {
            "check_name": self.check_name,
            "status": self.status,
            "message": self.message
        }


def to_decimal(value: Optional[str]) -> Optional[Decimal]:
    if value is None:
            return None

    value = str(value).strip()
    if not value:
            return None

    value = (
            value.replace(",", "")
            .replace("$", "")
            .replace("€", "")
            .replace("£", "")
            .replace("¥", "")
            .strip()
    )

    value = re.sub(r"^[A-Z]{3}\s*", "", value, flags=re.IGNORECASE)
    value = re.sub(r"\s*[A-Z]{3}$", "", value, flags=re.IGNORECASE)

    if value.startswith("(") and value.endswith(")"):
            value = "-" + value[1:-1]

    try:
            return Decimal(value)
    except InvalidOperation:
            return None


def validate_required_fields(invoice: InvoiceData):
    results = []
    required_fields = {
            "Vendor Name": invoice.vendor_name,
            "Invoice Number": invoice.invoice_number,
            "Currency": invoice.currency,
            "Grand Total": invoice.grand_total
    }

    for field_name, value in required_fields.items():
            if value is None or not str(value).strip():
                results.append(ValidationResult(
                    field_name, "WARNING", f"{field_name} is missing."
                ))
            else:
                results.append(ValidationResult(
                    field_name, "PASS", f"{field_name} is available."
                ))

    return results


def validate_invoice_dates(invoice: InvoiceData):
    results = []
    date_fields = {
            "Invoice Date": invoice.invoice_date,
            "Due Date": invoice.due_date
    }
    parsed_dates = {}

    for field_name, value in date_fields.items():
            if not value:
                results.append(ValidationResult(
                    field_name, "WARNING", f"{field_name} is not available."
                ))
                continue

            try:
                parsed_date = date.fromisoformat(value)
                parsed_dates[field_name] = parsed_date
                results.append(ValidationResult(
                    field_name, "PASS", f"{field_name} is a valid date."
                ))
            except ValueError:
                results.append(ValidationResult(
                    field_name, "FAIL", f"{field_name} has an invalid date format."
                ))

    invoice_date = parsed_dates.get("Invoice Date")
    due_date = parsed_dates.get("Due Date")

    if invoice_date and due_date:
            if due_date < invoice_date:
                results.append(ValidationResult(
                    "Date Consistency", "FAIL",
                    "Due date is earlier than invoice date."
                ))
            else:
                results.append(ValidationResult(
                    "Date Consistency", "PASS",
                    "Due date is not earlier than invoice date."
                ))

    return results


def validate_monetary_values(invoice: InvoiceData):
    results = []
    monetary_fields = {
            "Subtotal": invoice.subtotal,
            "Tax Amount": invoice.tax_amount,
            "Discount Amount": invoice.discount_amount,
            "Grand Total": invoice.grand_total
    }

    for field_name, value in monetary_fields.items():
            if value is None:
                continue

            amount = to_decimal(value)
            if amount is None:
                results.append(ValidationResult(
                    field_name, "FAIL",
                    f"{field_name} contains an invalid monetary value."
                ))
            elif amount < 0 and field_name != "Discount Amount":
                results.append(ValidationResult(
                    field_name, "WARNING",
                    f"{field_name} is negative and requires review."
                ))
            else:
                results.append(ValidationResult(
                    field_name, "PASS",
                    f"{field_name} has a valid numeric value."
                ))

    return results


def validate_line_items(invoice: InvoiceData):
    results = []
    if not invoice.line_items:
            return [ValidationResult(
                "Line Items", "WARNING", "No line items were extracted."
            )]

    calculated_subtotal = Decimal("0")
    complete_items = 0

    for index, item in enumerate(invoice.line_items, start=1):
            quantity = to_decimal(item.quantity)
            unit_price = to_decimal(item.unit_price)
            line_total = to_decimal(item.line_total)

            if quantity is None or unit_price is None:
                results.append(ValidationResult(
                    f"Line Item {index}", "WARNING",
                    "Quantity or unit price is missing or invalid."
                ))
                continue

            if quantity < 0 or unit_price < 0:
                results.append(ValidationResult(
                    f"Line Item {index}", "WARNING",
                    "Negative quantity or unit price requires review."
                ))
                continue

            expected_total = quantity * unit_price
            if line_total is not None:
                if line_total != expected_total:
                    results.append(ValidationResult(
                        f"Line Item {index}", "FAIL",
                        f"Expected {expected_total} but invoice shows {line_total}."
                    ))
                else:
                    results.append(ValidationResult(
                        f"Line Item {index}", "PASS",
                        "Line item calculation is correct."
                    ))
                calculated_subtotal += line_total
                complete_items += 1
            else:
                calculated_subtotal += expected_total
                complete_items += 1
                results.append(ValidationResult(
                    f"Line Item {index}", "WARNING",
                    "Line total missing; calculated from quantity and unit price."
                ))

    if complete_items == len(invoice.line_items):
            results.append(ValidationResult(
                "Calculated Line Subtotal", "PASS",
                f"Calculated line subtotal: {calculated_subtotal}"
            ))
    else:
            results.append(ValidationResult(
                "Calculated Line Subtotal", "WARNING",
                "Some line items could not be fully validated."
            ))

    return results


def validate_invoice_totals(invoice: InvoiceData):
    results = []
    subtotal = to_decimal(invoice.subtotal)
    tax = to_decimal(invoice.tax_amount)
    discount = to_decimal(invoice.discount_amount)
    grand_total = to_decimal(invoice.grand_total)

    if subtotal is not None and invoice.line_items:
            calculated_subtotal = Decimal("0")
            complete = True

            for item in invoice.line_items:
                line_total = to_decimal(item.line_total)
                if line_total is None:
                    quantity = to_decimal(item.quantity)
                    unit_price = to_decimal(item.unit_price)
                    if quantity is None or unit_price is None:
                        complete = False
                        break
                    line_total = quantity * unit_price
                calculated_subtotal += line_total

            if complete:
                if calculated_subtotal != subtotal:
                    results.append(ValidationResult(
                        "Subtotal Reconciliation", "FAIL",
                        f"Line items total {calculated_subtotal}, "
                        f"but invoice subtotal is {subtotal}."
                    ))
                else:
                    results.append(ValidationResult(
                        "Subtotal Reconciliation", "PASS",
                        "Line items match the invoice subtotal."
                    ))
            else:
                results.append(ValidationResult(
                    "Subtotal Reconciliation", "WARNING",
                    "Unable to completely reconcile line items."
                ))

    if subtotal is None or grand_total is None:
            results.append(ValidationResult(
                "Grand Total Reconciliation", "WARNING",
                "Subtotal or grand total is missing."
            ))
    elif tax is None or discount is None:
            results.append(ValidationResult(
                "Grand Total Reconciliation", "NOT_CHECKED",
                "Tax or discount is missing. Confirm whether "
                "the invoice includes these components before "
                "reconciling the grand total."
            ))
    else:
            expected_total = subtotal + tax - discount
            if expected_total != grand_total:
                results.append(ValidationResult(
                    "Grand Total Reconciliation", "FAIL",
                    f"Expected {expected_total}, "
                    f"but invoice shows {grand_total}."
                ))
            else:
                results.append(ValidationResult(
                    "Grand Total Reconciliation", "PASS",
                    "Grand total calculation is correct."
                ))

    return results


def validate_invoice(invoice: InvoiceData):
    results = []
    results.extend(validate_required_fields(invoice))
    results.extend(validate_invoice_dates(invoice))
    results.extend(validate_monetary_values(invoice))
    results.extend(validate_line_items(invoice))
    results.extend(validate_invoice_totals(invoice))
    return [result.to_dict() for result in results]
    
    
    