"""
Generates the "amount over tolerance" edge case: a normal invoice, PO
reference stated correctly, but the total comes in well beyond the PO's
tolerance - the realistic cause here is an unplanned freight surcharge,
not a data problem.

Tests app/decide.py's tolerance gate: this should come back FLAGGED, not
REJECTED. A real AP team doesn't want an automated system auto-rejecting
a legitimate vendor over a shipping surcharge - it should go to a human
who can see the reasoning and decide.
"""
import os

from generate_test_invoices import create_invoice_pdf, BASE_DIR

if __name__ == "__main__":
    out_dir = os.path.join(BASE_DIR, "invoices")
    os.makedirs(out_dir, exist_ok=True)

    # Nordholm Industrial Parts / PO-10241: $18,500.00, 5% tolerance.
    # Target total ~10.8% over - comfortably past tolerance, not a
    # borderline rounding case.
    totals = create_invoice_pdf(
        filepath=os.path.join(out_dir, "inv_over_tolerance_nordholm.pdf"),
        vendor_name="Nordholm Industrial Parts",
        vendor_address="4900 Foundry Row, Gary, IN 46402",
        invoice_number="INV-71029",
        invoice_date="2026-07-22",
        po_reference="PO-10241",
        line_items=[
            ("Replacement bearing assemblies - Line 2", 50, 350.00),
            ("Expedited freight surcharge", 1, 1800.00),
        ],
        tax_rate=0.0625,
    )
    variance_pct = abs(totals["total"] - 18500.00) / 18500.00 * 100
    print("Over-tolerance edge case created.")
    print("Totals:", totals)
    print(f"Variance vs PO-10241 ($18,500.00): {variance_pct:.2f}% (tolerance is 5%)")
