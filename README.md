# Invoice checker

Checks supplier invoices before payment and lists the ones a person should look at.
Built with Python and SQL, using the checks I know from accounts payable work.

**All data is made up.** No vendor, amount or GL code comes from a real company.

## What it checks

| Check | An invoice is held when |
|---|---|
| Order | there is no matching purchase order |
| Receipt | nothing was received, or more was billed than received |
| Price | the price is more than 2% over the order |
| Duplicate | the same vendor sends the same invoice number again, even typed differently |
| GL code | the code does not fit the vendor's category |
| PAN and GSTIN | the PAN inside the GSTIN is not the vendor's PAN |
| GST | the amount is wrong, or CGST/SGST is used where IGST belongs (or the reverse) |
| TDS | the deduction does not fit the type of service |

## Run it

```
pip install pandas pytest
python generate_data.py
python check_invoices.py
pytest
```

The held invoices, with reasons, go to `output/invoices_on_hold.csv`.

## Result

On 1,012 made-up invoices with 108 planted errors, it finds all 108 and holds no good invoice.
That shows the rules work as written. It does not show how they would do on real invoices,
because I planted the same kinds of errors the rules look for.

## Files

- `invoice_checker_demo.ipynb` walks through the results step by step
- `generate_data.py` makes the data and plants the errors
- `checks.sql` joins the tables and runs every check
- `check_invoices.py` runs the SQL and writes the report
- `test_checks.py` tests each check on a small example

## Limits

- One line per order and one invoice per order. Part deliveries billed on several invoices are not handled.
- TDS rates are for company vendors in India's 2025-26 tax year. Payment thresholds, missing PAN and
  lower-deduction certificates are left out, so do not use it for real tax work.
- GST is a flat 18%, and place of supply is taken from the vendor's state only.
- A duplicate with a completely different invoice number would be missed.

## How it was made

I built this with help from an AI assistant, which wrote the starting code. The checks come from
invoice work I have done by hand, and I added the PAN and GSTIN check myself.
