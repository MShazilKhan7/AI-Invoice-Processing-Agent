
from database.connection import get_connection

connection = get_connection()

try:
    invoice_columns = connection.execute(
        "PRAGMA table_info(invoices)"
    ).fetchall()

    tables = connection.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        ORDER BY name
        """
    ).fetchall()

    print("\nINVOICE COLUMNS:")
    for column in invoice_columns:
        print("-", column["name"])

    print("\nDATABASE TABLES:")
    for table in tables:
        print("-", table["name"])

finally:
    connection.close()
