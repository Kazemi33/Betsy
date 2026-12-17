import os
from pathlib import Path

import pyodbc
from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent.parent
load_dotenv(APP_DIR / ".env")


def connect(role):
    """Open a connection. role is 'reader' (read tools) or 'writer' (draft orders)."""
    if role not in ("reader", "writer"):
        raise ValueError("role must be 'reader' or 'writer'")

    user = os.getenv(f"DB_{role.upper()}_USER")
    password = os.getenv(f"DB_{role.upper()}_PASSWORD")

    connection_text = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={os.getenv('DB_SERVER')};"
        f"DATABASE={os.getenv('DB_NAME')};"
        f"UID={user};"
        f"PWD={password};"
        "Encrypt=no;"
    )
    return pyodbc.connect(connection_text)


if __name__ == "__main__":
    with connect("reader") as conn:
        count = conn.execute("SELECT COUNT(*) FROM betsy.SupplierInvoice").fetchone()
        print("Connect as reader. Number of invoices:", count)