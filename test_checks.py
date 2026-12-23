"""One small, hand-made invoice per rule, so each check is tested on its own."""
import pandas as pd
import pytest

from check_invoices import run_checks

GOOD = {"invoice_id": 1, "invoice_number": "INV-1", "vendor_id": "V1", "po_number": "PO1",
        "invoice_date": "2025-04-10", "quantity": 10, "unit_price": 100.0,
        "net_amount": 1000.0, "gl_code": "620200",
        "cgst": 90.0, "sgst": 90.0, "igst": 0.0, "tds": 100.0,
        "gstin": "09AAAAA0000A1Z5"}


def check(*invoices, orders=True, receipts=True):
    order = pd.DataFrame([{"po_number": "PO1", "vendor_id": "V1", "quantity": 10,
                           "unit_price": 100.0, "order_date": "2025-04-01"}])
    receipt = pd.DataFrame([{"receipt_id": "G1", "po_number": "PO1", "quantity_received": 10,
                             "receipt_date": "2025-04-05"}])
    return run_checks({
        "vendors": pd.DataFrame([{"vendor_id": "V1", "vendor_name": "Test",
                                  "state": "Uttar Pradesh", "category": "Professional fees",
                                  "pan": "AAAAA0000A"}]),
        "rules": pd.DataFrame([{"category": "Professional fees", "gl_code": "620200",
                                "tds_section": "194J", "tds_rate": 10, "gst_rate": 18}]),
        "orders": order if orders else order.iloc[0:0],
        "receipts": receipt if receipts else receipt.iloc[0:0],
        "invoices": pd.DataFrame(invoices),
    })


def test_good_invoice_is_paid():
    assert check(GOOD).loc[0, "status"] == "Pay"


def test_price_exactly_within_tolerance_is_paid():
    inv = dict(GOOD, unit_price=101.0, net_amount=1010.0, cgst=90.9, sgst=90.9, tds=101.0)
    assert check(inv).loc[0, "status"] == "Pay"


@pytest.mark.parametrize("change, reason", [
    ({"unit_price": 110.0, "net_amount": 1100.0, "cgst": 99.0, "sgst": 99.0, "tds": 110.0},
     "Price above order"),
    ({"quantity": 12, "net_amount": 1200.0, "cgst": 108.0, "sgst": 108.0, "tds": 120.0},
     "Billed more than received"),
    ({"gl_code": "640100"}, "GL code does not fit category"),
    ({"cgst": 0.0, "sgst": 0.0, "igst": 180.0}, "GST amount or type wrong"),
    ({"gstin": "09BBBBB0000B1Z5"}, "PAN does not match GSTIN"),
    ({"tds": 20.0}, "TDS wrong for this service"),
])
def test_each_error_is_named(change, reason):
    assert check(dict(GOOD, **change)).loc[0, "reasons"] == reason


def test_missing_order_and_receipt():
    assert check(GOOD, orders=False).loc[0, "reasons"] == "No matching order"
    assert check(GOOD, receipts=False).loc[0, "reasons"] == "Nothing received"


def test_retyped_invoice_number_is_a_duplicate():
    copy = dict(GOOD, invoice_id=2, invoice_number="inv 1", invoice_date="2025-04-16")
    result = check(GOOD, copy)
    assert list(result["status"]) == ["Pay", "Hold"]
    assert result.loc[1, "reasons"] == "Possible duplicate"
