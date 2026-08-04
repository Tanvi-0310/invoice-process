"""
Stage 4: turn match results into a decision, with the reasoning that led
there. Deliberately narrated as a list of checks and outcomes - "a clear,
reasoned decision ... with everything that happened in between visible"
is the actual ask in the brief, not just a status code.

Decision outcomes: "approved", "flagged", "rejected".
Gates that REJECT (hard stop, high confidence something is wrong):
  unapproved vendor, confirmed duplicate.
Gates that FLAG (send to a human, not confident enough to auto-clear):
  missing critical fields, no PO match, closed PO, amount outside
  tolerance (single or cumulative).
"""


def decide(structured, vendor_record, vendor_score, po, po_match_method,
           variance, is_duplicate, duplicate_of, cumulative_before):
    reasons = []

    # 1) Vendor identified at all? If extraction couldn't even get a name,
    #    that's a "we don't know" case - flag it, don't reject it.
    if not structured.get("vendor_name"):
        reasons.append("Vendor name could not be extracted from the invoice.")
        return _result("flagged", reasons)

    # 1b) Vendor approval - hard gate. A *known* but unapproved vendor is
    #    rejected regardless of how clean the rest of the invoice looks -
    #    this is a "we know and it's bad" case, not a "we don't know" one.
    if not vendor_record:
        reasons.append(
            f"Vendor '{structured.get('vendor_name')}' is not on the approved vendor list."
        )
        return _result("rejected", reasons)

    if vendor_score < 100:
        reasons.append(
            f"Vendor name matched '{vendor_record['name']}' at {vendor_score:.0f}% "
            f"confidence (invoice printed '{structured.get('vendor_name')}')."
        )

    # 2) Critical fields present? Sometimes the invoice is just missing
    #    what we need to decide anything - that goes to a human, not a
    #    guess.
    missing = [f for f in ("invoice_number", "total") if not structured.get(f)]
    if missing:
        reasons.append(f"Missing critical field(s): {', '.join(missing)}.")
        return _result("flagged", reasons)

    # 3) Duplicate check - hard gate. A true duplicate (same vendor, same
    #    invoice number already processed) is rejected outright, because
    #    paying it twice is the exact failure mode this exists to catch.
    if is_duplicate:
        reasons.append(
            f"Invoice number '{structured['invoice_number']}' was already processed "
            f"for this vendor (previous decision: {duplicate_of.get('decision')})."
        )
        return _result("rejected", reasons)

    # 4) PO match. No match at all means nothing to validate against.
    if not po:
        reasons.append("No purchase order could be matched by reference or by vendor + amount.")
        return _result("flagged", reasons)

    if po.get("status") == "closed":
        reasons.append(f"Matched PO {po['po_number']} is already closed/fully paid.")
        return _result("flagged", reasons)

    if po_match_method == "vendor_and_amount":
        reasons.append(
            f"Invoice did not state a usable PO reference; matched to {po['po_number']} "
            f"by vendor + closest amount instead."
        )
    else:
        reasons.append(f"Matched to {po['po_number']} by explicit PO reference.")

    invoice_total = structured["total"]

    # 5) Split billing - multiple invoices against one PO is legitimate as
    #    long as the running total (including this invoice) stays within
    #    the PO amount plus tolerance.
    if cumulative_before > 0:
        projected_total = cumulative_before + invoice_total
        over_pct = (projected_total - po["amount"]) / po["amount"] * 100 if po["amount"] else 0
        reasons.append(
            f"${cumulative_before:,.2f} already billed against {po['po_number']}; "
            f"this invoice brings the running total to ${projected_total:,.2f} "
            f"against a PO of ${po['amount']:,.2f}."
        )
        if over_pct > po["tolerance_pct"]:
            reasons.append(
                f"Running total exceeds the PO amount by {over_pct:.1f}%, "
                f"beyond the {po['tolerance_pct']}% tolerance."
            )
            return _result("flagged", reasons)
        return _result("approved", reasons)

    # 6) First invoice against this PO - straightforward tolerance check.
    if variance["within_tolerance"]:
        reasons.append(
            f"Invoice total ${invoice_total:,.2f} is within {po['tolerance_pct']}% "
            f"of the PO amount ${po['amount']:,.2f} (variance: {variance['variance_pct']}%)."
        )
        return _result("approved", reasons)

    reasons.append(
        f"Invoice total ${invoice_total:,.2f} differs from PO amount ${po['amount']:,.2f} "
        f"by {variance['variance_pct']}%, beyond the {po['tolerance_pct']}% tolerance."
    )
    return _result("flagged", reasons)


def _result(decision, reasons):
    return {"decision": decision, "reasons": reasons}
