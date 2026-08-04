"""
Generates the "scanned invoice" edge case: a real image-only PDF with no
extractable text layer, to test the OCR fallback in app/extract.py.

Approach: build the invoice normally (reusing create_invoice_pdf), render
it to an image, then re-embed that image into a fresh PDF as a flat
picture - the same way a flatbed scanner or a phone photo produces a PDF
that's pixels only, no selectable text underneath.

This intentionally keeps the "scan" crisp rather than adding noise/skew -
the goal is proving the detect-and-fall-back mechanism works end to end,
not stress-testing OCR accuracy under degraded image quality. Adding
realistic scan degradation would be a natural next iteration.
"""
import os
import io
import fitz  # PyMuPDF
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

from generate_test_invoices import create_invoice_pdf, BASE_DIR


def flatten_to_image_pdf(source_pdf_path, output_pdf_path, dpi=200):
    """Rasterizes page 1 of source_pdf_path (via PyMuPDF - no poppler
    needed) and re-embeds it as a picture in a brand new PDF - the output
    has zero underlying text layer."""
    doc = fitz.open(source_pdf_path)
    zoom = dpi / 72
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    doc.close()

    img_path = output_pdf_path.replace(".pdf", "_tmp.png")
    img.save(img_path)

    c = canvas.Canvas(output_pdf_path, pagesize=letter)
    page_w, page_h = letter
    c.drawImage(img_path, 0, 0, width=page_w, height=page_h)
    c.save()
    os.remove(img_path)


if __name__ == "__main__":
    out_dir = os.path.join(BASE_DIR, "invoices")
    os.makedirs(out_dir, exist_ok=True)

    tmp_clean_path = os.path.join(out_dir, "_tmp_clean_for_scan.pdf")
    scanned_path = os.path.join(out_dir, "inv_scanned_bluepeak.pdf")

    # Different vendor from the happy path, matched to PO-10235
    # ($12,800.00, 3% tolerance) so this is a distinct, realistic scenario.
    totals = create_invoice_pdf(
        filepath=tmp_clean_path,
        vendor_name="Bluepeak Logistics LLC",
        vendor_address="220 Harbor Industrial Blvd, Tacoma, WA 98421",
        invoice_number="INV-55102",
        invoice_date="2026-07-18",
        po_reference="PO-10235",
        line_items=[
            ("Freight - Portland to Denver, 3 truckloads", 3, 3900.00),
            ("Fuel surcharge - June", 1, 500.00),
        ],
        tax_rate=0.0625,
    )
    flatten_to_image_pdf(tmp_clean_path, scanned_path)
    os.remove(tmp_clean_path)
    print(f"Scanned-invoice edge case created: {scanned_path}")
    print("Underlying totals (for reference):", totals)
