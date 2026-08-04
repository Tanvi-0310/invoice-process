"""
Orchestrates the pipeline: extract -> structure -> match -> decide, then
logs the result. Single entry point for both run_demo.py and webapp.py -
each stage's output is captured in `stages`, which is what the live run
view renders.
"""
import os
import uuid
from datetime import datetime, timezone

from app.extract import extract_text
from app.structure import extract_fields_heuristic, extract_fields_llm
from app.match import (
    load_po_dataset, load_processed_invoices, save_processed_invoices,
    find_vendor, find_matching_po, check_amount_variance, check_duplicate,
    cumulative_billed,
)
from app.decide import decide

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PO_DATASET_PATH = os.path.join(BASE_DIR, "data", "po_dataset.json")
PROCESSED_PATH = os.path.join(BASE_DIR, "data", "processed_invoices.json")


def run_pipeline(pdf_path, use_llm_extraction=False):
    stages = []
    run_id = uuid.uuid4().hex[:8]

    raw_text, text_method = extract_text(pdf_path)
    stages.append({
        "stage": "extract_text",
        "status": "ok",
        "detail": f"method={text_method}, {len(raw_text)} chars extracted",
    })

    structured = extract_fields_llm(raw_text) if use_llm_extraction else extract_fields_heuristic(raw_text)
    stages.append({
        "stage": "structure_fields",
        "status": "ok" if not structured.get("extraction_warnings") else "warning",
        "detail": ", ".join(structured.get("extraction_warnings") or ["all fields parsed cleanly"]),
    })

    po_dataset = load_po_dataset(PO_DATASET_PATH)
    processed = load_processed_invoices(PROCESSED_PATH)

    vendor_record, vendor_score = find_vendor(structured.get("vendor_name"), po_dataset["approved_vendors"])
    po, po_match_method = (None, None)
    if vendor_record:
        po, po_match_method = find_matching_po(structured, po_dataset, vendor_record)
    variance = check_amount_variance(structured.get("total"), po)
    is_duplicate, duplicate_of = check_duplicate(structured, processed, vendor_record)
    cum_before = cumulative_billed(po, processed)

    stages.append({
        "stage": "match_po",
        "status": "ok" if po else "warning",
        "detail": (
            f"vendor {'matched: ' + vendor_record['name'] if vendor_record else 'not found'} "
            f"({vendor_score:.0f}% confidence); "
            f"PO {po['po_number'] if po else 'none'} ({po_match_method or 'n/a'})"
        ),
    })

    result = decide(
        structured, vendor_record, vendor_score, po, po_match_method,
        variance, is_duplicate, duplicate_of, cum_before,
    )
    stages.append({"stage": "decide", "status": result["decision"], "detail": result["reasons"]})

    record = {
        "run_id": run_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "file_name": os.path.basename(pdf_path),
        "text_extraction_method": text_method,
        "field_extraction_method": structured["extraction_method"],
        "vendor_name_raw": structured.get("vendor_name"),
        "vendor_id": vendor_record["vendor_id"] if vendor_record else None,
        "vendor_match_score": vendor_score,
        "invoice_number": structured.get("invoice_number"),
        "invoice_date": structured.get("invoice_date"),
        "po_reference_stated": structured.get("po_reference"),
        "po_number": po["po_number"] if po else None,
        "po_match_method": po_match_method,
        "subtotal": structured.get("subtotal"),
        "tax": structured.get("tax"),
        "total": structured.get("total"),
        "variance_pct": variance.get("variance_pct"),
        "is_duplicate": is_duplicate,
        "decision": result["decision"],
        "reasons": result["reasons"],
        "extraction_warnings": structured.get("extraction_warnings", []),
        "stages": stages,
    }

    processed.append(record)
    save_processed_invoices(PROCESSED_PATH, processed)
    return record


def print_run_summary(record):
    print(f"\n{'=' * 64}")
    print(f"Run {record['run_id']}  -  {record['file_name']}")
    print(f"{'=' * 64}")
    for stage in record["stages"]:
        detail = stage["detail"]
        if isinstance(detail, list):
            detail = "; ".join(detail)
        print(f"[{stage['status'].upper():^8}] {stage['stage']:<16} {detail}")
    print(f"\nDECISION: {record['decision'].upper()}")
    for r in record["reasons"]:
        print(f"  - {r}")
    print()
