"""Configuration example. Copy to ket_noi.py only on a NEW installation."""
import os
from pathlib import Path
import pyodbc
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent

def ket_noi_sql():
    load_dotenv(ROOT / ".env")
    driver = "ODBC Driver 18 for SQL Server"
    if driver not in pyodbc.drivers():
        print("Cần cài ODBC Driver 18 for SQL Server.")
        return None
    values = {k: os.getenv(v) for k, v in (
        ("SERVER", "DB_SERVER"), ("DATABASE", "DB_NAME"),
        ("UID", "DB_USER"), ("PWD", "DB_PASSWORD"))}
    if not all(values.values()):
        print("Thiếu thông tin cấu hình SQL Server trong .env.")
        return None
    options = ";".join(k + "={" + v.replace("}", "}}") + "}" for k,v in values.items())
    trust = "yes" if os.getenv("DB_TRUST_SERVER_CERTIFICATE") == "1" else "no"
    try:
        conn = pyodbc.connect("DRIVER={" + driver + "};" + options +
                              ";Encrypt=yes;TrustServerCertificate=" + trust, timeout=5)
        conn.timeout = 8
        return conn
    except pyodbc.Error:
        print("Không kết nối được SQL Server. Kiểm tra cấu hình và chứng chỉ.")
        return None
