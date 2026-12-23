-- Puts each invoice next to its order, receipt, vendor and tax rules, then runs the checks.
-- 1 means the check failed. Amounts allow 1 rupee for rounding.

WITH received AS (
    SELECT po_number, SUM(quantity_received) AS quantity_received
    FROM receipts
    GROUP BY po_number
),

numbered AS (
    -- "INV-20001" and "inv 20001" are the same bill, so tidy the number before comparing.
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY vendor_id, UPPER(REPLACE(REPLACE(invoice_number, '-', ''), ' ', ''))
               ORDER BY invoice_date, invoice_id
           ) AS copy_number
    FROM invoices
),

joined AS (
    SELECT i.*,
           v.vendor_name,
           v.category,
           v.state            AS vendor_state,
           v.pan,
           o.po_number        AS matched_po,
           o.unit_price       AS order_price,
           r.quantity_received,
           t.gl_code          AS expected_gl,
           t.tds_section,
           i.net_amount * t.tds_rate / 100.0 AS expected_tds,
           i.net_amount * t.gst_rate / 100.0 AS expected_gst
    FROM numbered i
    JOIN vendors v       ON v.vendor_id = i.vendor_id
    JOIN rules t         ON t.category  = v.category
    LEFT JOIN orders o   ON o.po_number = i.po_number AND o.vendor_id = i.vendor_id
    LEFT JOIN received r ON r.po_number = i.po_number
)

SELECT invoice_id, invoice_number, vendor_name, category, po_number, net_amount,
       gl_code, expected_gl, tds, ROUND(expected_tds, 2) AS expected_tds, tds_section,

       copy_number > 1                                            AS duplicate,
       matched_po IS NULL                                         AS no_order,
       quantity_received IS NULL                                  AS no_receipt,
       COALESCE(unit_price > order_price * (1 + :tolerance), 0)   AS price,
       COALESCE(quantity > quantity_received, 0)                  AS quantity,
       gl_code <> expected_gl                                     AS gl_code_wrong,

       -- Characters 3 to 12 of a GSTIN are the holder's PAN.
       SUBSTR(gstin, 3, 10) <> pan                                AS pan_mismatch,

       CASE WHEN vendor_state = :company_state
            THEN ABS(cgst - expected_gst / 2) > 1 OR ABS(sgst - expected_gst / 2) > 1 OR igst > 0
            ELSE ABS(igst - expected_gst) > 1 OR cgst + sgst > 0
       END                                                        AS gst,
       ABS(tds - expected_tds) > 1                                AS tds_wrong
FROM joined
ORDER BY invoice_id;
