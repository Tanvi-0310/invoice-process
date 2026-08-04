"""
Generates realistic test invoice PDFs for the AP automation pipeline.

Each call produces a clean, text-based PDF - the "happy path" format most
vendors send. The scanned/image-based edge case is generated separately
(see generate_scanned_invoice.py, added when we build that edge case).
"""
import os
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

BUYER = {
    "name": "Northwind Manufacturing Co.",
    "address": "1180 Ferry Street, Suite 400, Portland, OR 97209",
}


def create_invoice_pdf(
    filepath,
    vendor_name,
    vendor_address,
    invoice_number,
    invoice_date,
    line_items,  # list of (description, qty, unit_price)
    tax_rate=0.0625,
    po_reference=None,
    payment_terms="Net 30",
    notes=None,
):
    """Builds one invoice PDF and returns its computed totals."""
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(
        filepath, pagesize=letter,
        topMargin=0.7 * inch, bottomMargin=0.7 * inch,
        leftMargin=0.7 * inch, rightMargin=0.7 * inch,
    )
    story = []

    title_style = ParagraphStyle("InvoiceTitle", parent=styles["Title"], fontSize=20, spaceAfter=2)
    label_style = ParagraphStyle("Label", parent=styles["Normal"], fontSize=9, textColor=colors.grey)
    normal = styles["Normal"]

    story.append(Paragraph(vendor_name, title_style))
    story.append(Paragraph(vendor_address, normal))
    story.append(Spacer(1, 14))
    story.append(Paragraph("INVOICE", ParagraphStyle("H", parent=styles["Heading2"])))
    story.append(Spacer(1, 6))

    meta_rows = [
        ["Invoice #:", invoice_number, "Invoice date:", invoice_date],
        ["PO reference:", po_reference or "-", "Payment terms:", payment_terms],
    ]
    meta_table = Table(meta_rows, colWidths=[85, 140, 90, 140])
    meta_table.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 10))

    story.append(Paragraph("Bill to:", label_style))
    story.append(Paragraph(BUYER["name"], normal))
    story.append(Paragraph(BUYER["address"], normal))
    story.append(Spacer(1, 16))

    header = ["Description", "Qty", "Unit price", "Amount"]
    rows = [header]
    subtotal = 0.0
    for desc, qty, unit_price in line_items:
        amount = qty * unit_price
        subtotal += amount
        rows.append([desc, str(qty), f"${unit_price:,.2f}", f"${amount:,.2f}"])

    tax = round(subtotal * tax_rate, 2)
    total = round(subtotal + tax, 2)

    n_items = len(line_items)
    rows.append(["", "", "Subtotal", f"${subtotal:,.2f}"])
    rows.append(["", "", f"Tax ({tax_rate * 100:.2f}%)", f"${tax:,.2f}"])
    rows.append(["", "", "Total due", f"${total:,.2f}"])

    items_table = Table(rows, colWidths=[260, 50, 90, 90])
    style_cmds = [
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("LINEBELOW", (0, 0), (-1, 0), 0.75, colors.black),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LINEABOVE", (2, n_items + 1), (-1, n_items + 1), 0.5, colors.grey),
        ("FONTNAME", (2, n_items + 3), (-1, n_items + 3), "Helvetica-Bold"),
        ("LINEABOVE", (2, n_items + 3), (-1, n_items + 3), 0.75, colors.black),
    ]
    items_table.setStyle(TableStyle(style_cmds))
    story.append(items_table)

    if notes:
        story.append(Spacer(1, 16))
        story.append(Paragraph(f"Notes: {notes}", label_style))

    doc.build(story)
    return {"subtotal": round(subtotal, 2), "tax": tax, "total": total}


if __name__ == "__main__":
    out_dir = os.path.join(BASE_DIR, "invoices")
    os.makedirs(out_dir, exist_ok=True)

    # Happy path: clean text PDF, exact match to PO-10234 ($4,250.00)
    totals = create_invoice_pdf(
        filepath=os.path.join(out_dir, "inv_happy_path.pdf"),
        vendor_name="Acme Office Supplies Inc.",
        vendor_address="4410 Distribution Way, Reno, NV 89506",
        invoice_number="INV-88213",
        invoice_date="2026-07-15",
        po_reference="PO-10234",
        line_items=[
            ("Ergonomic office chair - model EC-200", 10, 300.00),
            ("Standing desk converter - model SD-40", 5, 200.00),
        ],
        tax_rate=0.0625,
    )
    print("Happy path invoice created:", totals)
