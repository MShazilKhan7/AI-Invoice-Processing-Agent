
CREATE TABLE IF NOT EXISTS vendors (
    vendor_id INTEGER PRIMARY KEY AUTOINCREMENT,
    vendor_name TEXT NOT NULL,
    tax_id TEXT UNIQUE,
    status TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'INACTIVE', 'BLOCKED')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id INTEGER PRIMARY KEY AUTOINCREMENT,
    vendor_id INTEGER,
    invoice_number TEXT NOT NULL,
    invoice_date TEXT,
    currency TEXT,
    grand_total TEXT,
    file_hash TEXT,

    filename TEXT,
    document_path TEXT,
    invoice_data_json TEXT,
    validation_results_json TEXT,
    vendor_result_json TEXT,
    duplicate_result_json TEXT,
    po_result_json TEXT,
    updated_at TEXT,

    processing_status TEXT NOT NULL DEFAULT 'RECEIVED',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (vendor_id) REFERENCES vendors(vendor_id)
);

CREATE INDEX IF NOT EXISTS idx_invoice_identity
ON invoices(vendor_id, invoice_number);

CREATE INDEX IF NOT EXISTS idx_invoice_file_hash
ON invoices(file_hash);


CREATE TABLE IF NOT EXISTS purchase_orders (
    purchase_order_id INTEGER PRIMARY KEY AUTOINCREMENT,
    po_number TEXT NOT NULL UNIQUE,
    vendor_id INTEGER NOT NULL,
    currency TEXT NOT NULL,
    total_amount TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'OPEN'
        CHECK (status IN ('OPEN', 'CLOSED', 'CANCELLED')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (vendor_id) REFERENCES vendors(vendor_id)
);

CREATE TABLE IF NOT EXISTS purchase_order_items (
    po_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_order_id INTEGER NOT NULL,
    description TEXT NOT NULL,
    quantity TEXT NOT NULL,
    unit_price TEXT NOT NULL,
    line_total TEXT NOT NULL,
    FOREIGN KEY (purchase_order_id)
        REFERENCES purchase_orders(purchase_order_id)
);

CREATE INDEX IF NOT EXISTS idx_po_number
ON purchase_orders(po_number);


CREATE TABLE IF NOT EXISTS invoice_reviews (
    review_id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_id INTEGER NOT NULL,
    decision TEXT NOT NULL
        CHECK (decision IN ('APPROVED', 'REJECTED')),
    reviewer TEXT NOT NULL,
    reason TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (invoice_id)
        REFERENCES invoices(invoice_id)
);

CREATE TABLE IF NOT EXISTS invoice_audit_logs (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_id INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    actor TEXT NOT NULL,
    details_json TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (invoice_id)
        REFERENCES invoices(invoice_id)
);

CREATE INDEX IF NOT EXISTS idx_invoice_reviews_invoice
ON invoice_reviews(invoice_id);

CREATE INDEX IF NOT EXISTS idx_invoice_audit_invoice
ON invoice_audit_logs(invoice_id);