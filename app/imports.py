"""Normalize common order exports without saving the uploaded file."""
from io import BytesIO
from zipfile import ZipFile
import re

import numpy as np
import pandas as pd

ALIASES = {
    "Invoice": ["invoice", "invoice no", "order id", "invoice id"],
    "InvoiceDate": ["invoice date", "order date", "date"],
    "Description": ["description", "product", "product name", "item"],
    "Customer ID": ["customer id", "customerid", "client id"],
    "Country": ["country", "market"], "Quantity": ["quantity", "qty", "units"],
    "Price": ["price", "unit price"], "Revenue": ["sales", "revenue", "net sales"],
    "Profit": ["profit"], "Stock": ["stock", "stock quantity", "on hand"],
    "Supplier": ["supplier"], "Category": ["category"], "Product ID": ["product id", "sku"],
}


def key(text):
    return re.sub(r"[\s_-]", "", str(text).lower())


def read_upload(raw, name):
    if not raw or len(raw) > 150_000_000:
        raise ValueError("Select a nonempty CSV or XLSX up to 150 MB.")
    try:
        if name.lower().endswith(".xlsx"):
            with ZipFile(BytesIO(raw)) as book:
                if sum(x.file_size for x in book.infolist()) > 200_000_000:
                    raise ValueError("Workbook too large")
            df = pd.read_excel(BytesIO(raw), dtype=str, engine="openpyxl")
        elif name.lower().endswith(".csv"):
            df = pd.read_csv(BytesIO(raw), dtype=str, encoding="utf-8-sig")
        else:
            raise ValueError("Unsupported format")
    except Exception as exc:
        raise ValueError("Cannot read file. Check UTF-8 CSV or the first XLSX sheet and size.") from exc
    if not 1 <= len(df) <= 1_000_000:
        raise ValueError("Provide 1 to 1,000,000 rows.")
    names = {key(c): c for c in df}
    mapping = {}
    for field, aliases in ALIASES.items():
        matches = {names[key(a)] for a in aliases if key(a) in names}
        if len(matches) > 1:
            raise ValueError(f"Keep only one column for {field}.")
        if matches:
            mapping[matches.pop()] = field
    df = df[list(mapping)].rename(columns=mapping)
    if "Description" not in df and "Product ID" in df:
        df["Description"] = df["Product ID"]
    missing = sorted({"InvoiceDate", "Description", "Quantity"} - set(df))
    if missing or not {"Price", "Revenue"}.intersection(df):
        raise ValueError("Required columns: Date, Product, Quantity and either Sales or Unit Price.")
    if "Invoice" not in df:
        df["Invoice"] = np.arange(len(df))
    if "Customer ID" not in df:
        df["Customer ID"] = pd.Series(index=df.index, dtype="string")
    if "Country" not in df:
        df["Country"] = "Unknown"
    for col in ["Country", "Customer ID", "Description", "Invoice"]:
        df[col] = df[col].astype("string").str.strip().replace("", pd.NA)
    df["Country"] = df.Country.fillna("Unknown")
    df["InvoiceDate"] = pd.to_datetime(df.InvoiceDate, errors="coerce", format="mixed")
    if (df[["Description", "Invoice", "InvoiceDate"]].isna().any().any()
            or str(df.InvoiceDate.dtype) != "datetime64[ns]"
            or not df.InvoiceDate.dt.year.between(1900, 2200).all()):
        raise ValueError("Check blank IDs, products or dates. Use YYYY-MM-DD without a timezone.")
    for col in ["Quantity", "Price", "Revenue", "Profit", "Stock"]:
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            if not np.isfinite(df[col]).all():
                raise ValueError(f"Check numeric values in {col}.")
    if (df.Quantity == 0).any() or ("Stock" in df and (df.Stock < 0).any()):
        raise ValueError("Use nonzero quantities and nonnegative stock.")
    if "Revenue" not in df:
        df["Revenue"] = df.Quantity * df.Price
    # Net Sales is authoritative when the source quotes a pre-discount unit price.
    df["Price"] = df.Revenue / df.Quantity
    if not np.isfinite(df.Price).all() or (df.Price < 0).any():
        raise ValueError("Returns must have negative quantities and negative sales.")
    return df

