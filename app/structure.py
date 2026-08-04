"""
Stage 2: turn raw invoice text into a structured record.

extract_fields_heuristic() is the default - regex, fast, deterministic,
reliable as long as the vendor uses common invoice conventions.
extract_fields_llm() is the fallback for a layout the heuristic can't
parse; that gap is the real problem PS-1 describes ("different vendors
format them differently"). Requires ANTHROPIC_API_KEY and `pip install
anthropic`.
"""
import re
import json

MONEY = r"\$?([\d,]+\.\d{2})"

LINE_ITEM_RE = re.compile(
    r"^(?P<desc>.+?)\s+(?P<qty>\d+(?:\.\d+)?)\s+\$?(?P<price>[\d,]+\.\d{2})\s+\$?(?P<amount>[\d,]+\.\d{2})$"
)
# Fallback for when qty didn't OCR cleanly (an isolated digit in a
# mostly-blank column is genuinely hard for Tesseract to catch).
# Captures description + price + amount without qty instead of
# dropping the line item.
LINE_ITEM_NO_QTY_RE = re.compile(
    r"^(?P<desc>.+?)\s+\$?(?P<price>[\d,]+\.\d{2})\s+\$?(?P<amount>[\d,]+\.\d{2})$"
)


def extract_fields_heuristic(raw_text):
    warnings = []
    lines = [l.strip() for l in raw_text.splitlines() if l.strip()]

    invoice_number = _search(r"Invoice\s*#\s*:?\s*([A-Za-z0-9\-]*\d[A-Za-z0-9\-]*)", raw_text)
    invoice_date = _search(
        r"Invoice\s*date\s*:?\s*(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4})", raw_text
    )
    po_reference = _search(
        r"P\.?O\.?\s*(?:reference|number|#)?\s*:?\s*([A-Za-z0-9\-]*\d[A-Za-z0-9\-]*)", raw_text
    )

    # Heuristic: vendor letterhead is usually the first line of the page.
    # This is the weakest assumption in the parser and the first thing to
    # revisit if a new vendor's layout breaks it.
    vendor_name = lines[0] if lines else None

    subtotal = _last_money(r"Sub\s*total\s*:?\s*" + MONEY, raw_text)
    tax = _last_money(r"Tax[^:$\n]*:?\s*" + MONEY, raw_text)
    total = _last_money(r"(?:Total\s*due|Total\s*:|Amount\s*due)\s*:?\s*" + MONEY, raw_text)
    line_items = _extract_line_items(raw_text)

    if not invoice_number:
        warnings.append("invoice_number not found")
    if not po_reference:
        warnings.append("po_reference not found")
    if total is None:
        warnings.append("total not found")
    if not line_items:
        warnings.append("no line items parsed")

    return {
        "vendor_name": vendor_name,
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "po_reference": po_reference,
        "line_items": line_items,
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
        "extraction_method": "heuristic",
        "extraction_warnings": warnings,
    }


def extract_fields_llm(raw_text, model="claude-sonnet-5"):
    """LLM fallback for layouts the heuristic can't parse. Model IDs
    change over time - verify against docs.claude.com if this is
    running long after it was written."""
    import anthropic

    client = anthropic.Anthropic()
    prompt = f"""Extract structured data from this invoice text. Return ONLY
valid JSON (no markdown, no commentary) matching exactly this shape:

{{
  "vendor_name": string or null,
  "invoice_number": string or null,
  "invoice_date": string or null (YYYY-MM-DD if determinable),
  "po_reference": string or null,
  "line_items": [{{"description": string, "qty": number, "unit_price": number, "amount": number}}],
  "subtotal": number or null,
  "tax": number or null,
  "total": number or null
}}

Invoice text:
---
{raw_text}
---"""

    response = client.messages.create(
        model=model,
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    text = response.content[0].text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    data = json.loads(text)
    data["extraction_method"] = "llm"
    data["extraction_warnings"] = []
    return data


def _search(pattern, text):
    m = re.search(pattern, text, re.IGNORECASE)
    return m.group(1).strip() if m else None


def _last_money(pattern, text):
    matches = re.findall(pattern, text, re.IGNORECASE)
    if not matches:
        return None
    return float(matches[-1].replace(",", ""))


def _extract_line_items(raw_text):
    """Matches rows like 'chair - model EC-200  10  $300.00  $3,000.00':
    description, qty, unit price, amount. Most likely spot to need the
    LLM fallback on an unfamiliar layout."""
    items = []
    for line in raw_text.splitlines():
        line = line.strip()
        if not line or line.lower().startswith(("subtotal", "tax", "total", "description")):
            continue

        m = LINE_ITEM_RE.match(line)
        if m:
            items.append({
                "description": m.group("desc").strip(),
                "qty": float(m.group("qty")),
                "unit_price": float(m.group("price").replace(",", "")),
                "amount": float(m.group("amount").replace(",", "")),
            })
            continue

        m = LINE_ITEM_NO_QTY_RE.match(line)
        if m:
            items.append({
                "description": m.group("desc").strip(),
                "qty": None,
                "unit_price": float(m.group("price").replace(",", "")),
                "amount": float(m.group("amount").replace(",", "")),
            })
    return items
