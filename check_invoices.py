"""Check invoices before payment and list the ones a person should look at."""
import sqlite3
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
TABLES = ["vendors", "rules", "orders", "receipts", "invoices"]
COMPANY_STATE = "Uttar Pradesh"
PRICE_TOLERANCE = 0.02  # accept up to 2% over the order price

REASONS = {
    "duplicate": "Possible duplicate",
    "no_order": "No matching order",
    "no_receipt": "Nothing received",
    "price": "Price above order",
    "quantity": "Billed more than received",
    "gl_code_wrong": "GL code does not fit category",
    "pan_mismatch": "PAN does not match GSTIN",
    "gst": "GST amount or type wrong",
    "tds_wrong": "TDS wrong for this service",
}


def run_checks(tables):
    """Load the tables into SQLite, run checks.sql, and return one row per invoice."""
    con = sqlite3.connect(":memory:")
    for name in TABLES:
        tables[name].to_sql(name, con, index=False)
    result = pd.read_sql(
        (HERE / "checks.sql").read_text(), con,
        params={"tolerance": PRICE_TOLERANCE, "company_state": COMPANY_STATE},
    )
    con.close()
    flags = result[list(REASONS)].astype(bool)
    result["reasons"] = [
        "; ".join(REASONS[c] for c in REASONS if row[c]) for _, row in flags.iterrows()
    ]
    result["status"] = result["reasons"].map(lambda r: "Hold" if r else "Pay")
    return result


def load_tables(folder=HERE / "data"):
    text = {"gl_code": str}
    return {n: pd.read_csv(folder / f"{n}.csv", dtype=text, keep_default_na=False)
            for n in TABLES}


def main():
    result = run_checks(load_tables())
    held = result[result["status"] == "Hold"]

    out = HERE / "output"
    out.mkdir(exist_ok=True)
    keep = ["invoice_id", "invoice_number", "vendor_name", "category", "po_number",
            "net_amount", "gl_code", "expected_gl", "tds", "expected_tds", "tds_section",
            "reasons"]
    held[keep].to_csv(out / "invoices_on_hold.csv", index=False)

    print(f"Checked {len(result)} invoices: {len(result) - len(held)} to pay, {len(held)} on hold.\n")
    print(held["reasons"].str.split("; ").explode().value_counts().to_string())

    planted = set(pd.read_csv(HERE / "data" / "answer_key.csv")["invoice_id"])
    found = set(held["invoice_id"])
    print(f"\nPlanted errors found: {len(planted & found)} of {len(planted)}")
    print(f"Good invoices held by mistake: {len(found - planted)}")


if __name__ == "__main__":
    main()
