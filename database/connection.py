
import os
import sqlite3

from pathlib import Path
from dotenv import load_dotenv


load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATABASE_PATH = Path(
    os.getenv("DATABASE_PATH", "data/invoices.db")
)

if not DATABASE_PATH.is_absolute():
    DATABASE_PATH = PROJECT_ROOT / DATABASE_PATH


def get_connection():

    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(
        str(DATABASE_PATH),
        timeout=10
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def initialize_database():
    schema_path = Path(__file__).with_name("schema.sql")

    with get_connection() as connection:
        schema = schema_path.read_text(encoding="utf-8")
        connection.executescript(schema)

        migrate_database(connection)
        
        
def migrate_database(connection):
    existing_columns = {
        row["name"]
        for row in connection.execute(
            "PRAGMA table_info(invoices)"
        ).fetchall()
    }

    new_columns = {
        "filename": "TEXT",
        "document_path": "TEXT",
        "invoice_data_json": "TEXT",
        "validation_results_json": "TEXT",
        "vendor_result_json": "TEXT",
        "duplicate_result_json": "TEXT",
        "po_result_json": "TEXT",
        "updated_at": "TEXT",
    }

    for column_name, column_type in new_columns.items():
        if column_name not in existing_columns:
            connection.execute(
                f"ALTER TABLE invoices ADD COLUMN "
                f"{column_name} {column_type}"
            )