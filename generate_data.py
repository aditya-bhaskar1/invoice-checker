"""Make a fictional set of orders, receipts and invoices, with known errors planted in it.

Every vendor, amount and GL code here is invented. Nothing comes from a real company.
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).parent / "data"
COMPANY_STATE = "Uttar Pradesh"
STATES = ["Uttar Pradesh", "Uttar Pradesh", "Delhi", "Maharashtra", "Karnataka"]
STATE_CODES = {"Uttar Pradesh": "09", "Delhi": "07", "Maharashtra": "27", "Karnataka": "29"}

# category: (GL code, TDS section, TDS %, GST %)
# Rates are for a company vendor in India's 2025-26 tax year. See README for limits.
RULES = {
    "Site maintenance": ("610100", "194C", 2, 18),
    "Professional fees": ("620200", "194J", 10, 18),
    "Technical services": ("620300", "194J", 2, 18),
    "Office rent": ("630100", "194I", 10, 18),
    "Office supplies": ("640100", "None", 0, 18),
}

ERRORS = ["duplicate", "price", "quantity", "no_receipt", "no_order", "gl_code", "gst", "tds"]


def write(name, rows):
    with open(DATA / name, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def add_tax(inv, vendor_state, gst_rate, tds_rate):
    """GST splits into CGST + SGST inside the state, and is IGST across states."""
    net = inv["net_amount"]
    gst = round(net * gst_rate / 100, 2)
    same_state = vendor_state == COMPANY_STATE
    inv["cgst"] = inv["sgst"] = round(gst / 2, 2) if same_state else 0
    inv["igst"] = 0 if same_state else gst
    inv["tds"] = round(net * tds_rate / 100, 2)  # TDS is worked out before GST


def fake_pan(i):
    """A made-up PAN. The 0000 in the middle marks it as not real."""
    return f"SAMP{chr(65 + i % 26)}0000{chr(65 + i // 26)}"


def add_gstins(vendors, invoices, answers, errors_each):
    """Print a GSTIN on every invoice, then put another company's PAN inside a few of them."""
    rng = random.Random(99)
    by_id = {v["vendor_id"]: v for v in vendors}
    for inv in invoices:
        vendor = by_id[inv["vendor_id"]]
        inv["gstin"] = f"{STATE_CODES[vendor['state']]}{vendor['pan']}1Z5"

    used = {a["invoice_id"] for a in answers}
    clean = [inv for inv in invoices if inv["invoice_id"] not in used]
    for inv in rng.sample(clean, errors_each):
        vendor = by_id[inv["vendor_id"]]
        other = rng.choice([v for v in vendors if v is not vendor])
        inv["gstin"] = f"{STATE_CODES[vendor['state']]}{other['pan']}1Z5"
        answers.append({"invoice_id": inv["invoice_id"], "error": "pan_mismatch"})


def main(n_orders=1000, errors_each=12, seed=7):
    random.seed(seed)
    DATA.mkdir(exist_ok=True)

    vendors = [
        {"vendor_id": f"V{i:03d}", "vendor_name": f"Sample Vendor {i:03d}",
         "state": random.choice(STATES), "category": random.choice(list(RULES))}
        for i in range(1, 61)
    ]
    for i, vendor in enumerate(vendors):
        vendor["pan"] = fake_pan(i)
    rules = [
        {"category": c, "gl_code": r[0], "tds_section": r[1], "tds_rate": r[2], "gst_rate": r[3]}
        for c, r in RULES.items()
    ]

    chosen = random.sample(range(n_orders), errors_each * len(ERRORS))
    planted = {idx: ERRORS[k % len(ERRORS)] for k, idx in enumerate(chosen)}

    orders, receipts, invoices, answers = [], [], [], []
    for i in range(n_orders):
        vendor = random.choice(vendors)
        gl, _, tds_rate, gst_rate = RULES[vendor["category"]]
        qty = random.randint(5, 200)
        price = round(random.uniform(200, 5000), 2)
        ordered = date(2025, 4, 1) + timedelta(days=random.randint(0, 80))
        po = f"PO{10000 + i}"
        error = planted.get(i)

        billed_qty = qty
        # Honest invoices can still differ by up to 1%, so the checker needs a tolerance.
        billed_price = round(price * random.choice([1, 1, 1, 1.005, 1.01]), 2)
        if error == "price":
            billed_price = round(price * random.uniform(1.05, 1.25), 2)
        if error == "quantity":
            billed_qty = qty + random.randint(1, 20)

        if error != "no_order":
            orders.append({"po_number": po, "vendor_id": vendor["vendor_id"],
                           "quantity": qty, "unit_price": price, "order_date": ordered})
        if error != "no_receipt":
            receipts.append({"receipt_id": f"GRN{50000 + i}", "po_number": po,
                             "quantity_received": qty,
                             "receipt_date": ordered + timedelta(days=5)})

        inv = {"invoice_id": len(invoices) + 1, "invoice_number": f"INV-{20000 + i}",
               "vendor_id": vendor["vendor_id"], "po_number": po,
               "invoice_date": ordered + timedelta(days=9),
               "quantity": billed_qty, "unit_price": billed_price,
               "net_amount": round(billed_qty * billed_price, 2), "gl_code": gl}
        add_tax(inv, vendor["state"], gst_rate, tds_rate)

        if error == "gl_code":
            inv["gl_code"] = random.choice([r[0] for r in RULES.values() if r[0] != gl])
        if error == "gst":  # right total, wrong type of GST
            if inv["igst"]:
                inv["cgst"] = inv["sgst"] = round(inv["igst"] / 2, 2)
                inv["igst"] = 0
            else:
                inv["igst"] = round(inv["cgst"] + inv["sgst"], 2)
                inv["cgst"] = inv["sgst"] = 0
        if error == "tds":
            wrong = random.choice([r for r in (0, 2, 10) if r != tds_rate])
            inv["tds"] = round(inv["net_amount"] * wrong / 100, 2)

        invoices.append(inv)
        if error == "duplicate":  # same bill sent again, number typed differently
            copy = dict(inv, invoice_id=len(invoices) + 1,
                        invoice_number=f"inv {20000 + i}",
                        invoice_date=inv["invoice_date"] + timedelta(days=6))
            invoices.append(copy)
            answers.append({"invoice_id": copy["invoice_id"], "error": error})
        elif error:
            answers.append({"invoice_id": inv["invoice_id"], "error": error})

    add_gstins(vendors, invoices, answers, errors_each)

    write("vendors.csv", vendors)
    write("rules.csv", rules)
    write("orders.csv", orders)
    write("receipts.csv", receipts)
    write("invoices.csv", invoices)
    write("answer_key.csv", answers)
    print(f"Made {len(invoices)} invoices with {len(answers)} planted errors.")


if __name__ == "__main__":
    main()
