"""
Stage 3: match a structured invoice against the PO dataset and check for
duplicates. This is where most of the "judgment" lives - decide.py just
narrates what these checks found.
"""
import os
import json
from rapidfuzz import fuzz

FUZZY_VENDOR_THRESHOLD = 85  # 0-100, rapidfuzz token_sort_ratio


def load_po_dataset(path):
    with open(path) as f:
        return json.load(f)


def load_processed_invoices(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return json.load(f)


def save_processed_invoices(path, records):
    with open(path, "w") as f:
        json.dump(records, f, indent=2)


def find_vendor(vendor_name, approved_vendors):
    """Exact match first, then fuzzy - handles minor formatting drift like
    'Acme Office Supplies' printed where the approved list has
    'Acme Office Supplies Inc.'."""
    if not vendor_name:
        return None, 0
    for v in approved_vendors:
        if v["name"].lower() == vendor_name.lower():
            return v, 100
    best, best_score = None, 0
    for v in approved_vendors:
        score = fuzz.token_sort_ratio(vendor_name.lower(), v["name"].lower())
        if score > best_score:
            best, best_score = v, score
    if best_score >= FUZZY_VENDOR_THRESHOLD:
        return best, best_score
    return None, best_score


def find_matching_po(structured, po_dataset, vendor_record):
    """PO reference first (the common case). If it's missing or doesn't
    resolve, fall back to vendor + closest amount - invoices sometimes
    omit the PO number, and an AP analyst would still look it up rather
    than stalling."""
    pos = po_dataset["purchase_orders"]
    po_ref = (structured.get("po_reference") or "").strip().upper()

    if po_ref:
        for po in pos:
            if po["po_number"].upper() == po_ref:
                return po, "po_reference"

    if vendor_record:
        candidates = [po for po in pos if po["vendor_id"] == vendor_record["vendor_id"]]
        invoice_total = structured.get("total")
        if invoice_total is not None and candidates:
            candidates.sort(key=lambda po: abs(po["amount"] - invoice_total))
            closest = candidates[0]
            variance_pct = abs(closest["amount"] - invoice_total) / closest["amount"] * 100
            if variance_pct <= max(closest["tolerance_pct"] * 3, 10):
                return closest, "vendor_and_amount"

    return None, None


def check_amount_variance(invoice_total, po):
    if invoice_total is None or po is None:
        return {"within_tolerance": False, "variance_pct": None}
    variance_pct = abs(invoice_total - po["amount"]) / po["amount"] * 100
    return {
        "within_tolerance": variance_pct <= po["tolerance_pct"],
        "variance_pct": round(variance_pct, 2),
    }


def check_duplicate(structured, processed_invoices, vendor_record):
    """
    True duplicate: same vendor + same invoice number already processed
    (a resend, whether accidental or not).
    NOT a duplicate: same vendor + same PO billed again under a
    *different* invoice number - that's legitimate split billing, handled
    by cumulative_billed() below instead of getting rejected here.
    """
    if not vendor_record or not structured.get("invoice_number"):
        return False, None
    for rec in processed_invoices:
        if (
            rec.get("vendor_id") == vendor_record["vendor_id"]
            and (rec.get("invoice_number") or "").lower() == structured["invoice_number"].lower()
        ):
            return True, rec
    return False, None


def cumulative_billed(po, processed_invoices):
    """Sum already billed and approved against this PO, needed to judge
    split billing (edge case 4) against the PO's own tolerance."""
    if not po:
        return 0.0
    return sum(
        rec["total"] for rec in processed_invoices
        if rec.get("po_number") == po["po_number"] and rec.get("decision") == "approved"
        and rec.get("total") is not None
    )
