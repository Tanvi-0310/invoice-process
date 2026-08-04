"""
Generates the "missing PO reference" edge case: a normal, clean, text-based
invoice where the vendor simply didn't state a PO number - a common real
scenario (plenty of vendor invoice templates just don't have that field).

Tests app/match.py's fallback: no usable po_reference -> match by
vendor + closest amount instead of an exact PO lookup.
"""
import os

from generate_test_invoices import create_invoice_pdf, BASE_DIR

if __name__ == "__main__":
    out_dir = os.path.join(BASE_DIR, "invoices")
    os.makedirs(out_dir, exist_ok=True)

    # Meridian Cloud Services / PO-10240: $9,600.00, 1% tolerance - the
    # tightest tolerance in the dataset, a good test that the fallback
    # match still respects the matched PO's own rules correctly.
    totals = create_invoice_pdf(
        filepath=os.path.join(out_dir, "inv_missing_po_meridian.pdf"),
        vendor_name="Meridian Cloud Services",
        vendor_address="88 Cirrus Way, Austin, TX 78701",
        invoice_number="INV-30044",
        invoice_date="2026-07-20",
        po_reference=None,  # the point of this edge case
        line_items=[
            ("Annual cloud hosting - compute tier", 1, 8500.00),
            ("Annual cloud hosting - storage tier", 1, 575.00),
        ],
        tax_rate=0.0625,
    )
    print("Missing-PO-reference edge case created.")
    print("Totals:", totals)
