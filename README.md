# Invoice processing pipeline — PS-1

Take-home build for the Zamp AI Solutions Associate case study.

## What this does

Takes an invoice PDF, decides **approved / flagged / rejected**, and shows
the reasoning that led there. Built in four stages:

1. **extract** (`app/extract.py`) — pull raw text out of the PDF. Tries the
   text layer first; falls back to OCR (pytesseract) if the PDF is a scan.
2. **structure** (`app/structure.py`) — turn raw text into fields (vendor,
   invoice #, PO ref, line items, total). Regex/heuristics by default; an
   LLM-based extractor (Claude) is a drop-in swap for messy layouts.
3. **match** (`app/match.py`) — find the vendor and PO, check amount
   tolerance, check for duplicates, track cumulative billing per PO.
4. **decide** (`app/decide.py`) — apply the actual business rules and
   produce a decision plus a plain-English reasons list.

`app/pipeline.py` runs all four and logs every run to
`data/processed_invoices.json` — this doubles as the duplicate-check
memory *and* the future dashboard's data source.

## Design decisions worth defending out loud

- **Rules for judgment, AI for reading.** Tolerance math, duplicate
  detection, and vendor approval are plain code — deterministic and
  auditable, which matters in finance. AI is scoped to *extraction*,
  where vendor format variation actually breaks regex. That split is a
  real design opinion, not a default.
- **Reject vs. flag are different confidence levels, not synonyms.**
  Reject = high confidence something is wrong (unapproved vendor,
  confirmed duplicate). Flag = not enough information to auto-clear
  (missing fields, no PO match, amount over tolerance). An AP team
  doesn't want false rejections; a flag gets resolved by a human, a
  reject implies "don't pay this."
- **A missing vendor name is not the same as an unapproved vendor.** One
  is "we don't know" (flag), the other is "we know, and it's not
  allowed" (reject). Collapsing these into one path was the first
  version's mistake — worth mentioning in the interview as an example of
  iterating on your own logic.
- **Split billing is handled, not just detected.** A vendor splitting one
  PO into two invoices is normal, not fraud — the pipeline tracks
  cumulative billing per PO instead of comparing each invoice to the PO
  amount in isolation.
- **OCR text needs its layout put back before parsing.** First version
  called `pytesseract.image_to_string()` and fed the result straight into
  the same regexes used for native PDF text. On a real generated scan it
  came back "flagged: total not found" — Tesseract's default output
  reads the page as one text stream and doesn't guarantee it keeps a
  table's rows together, so "Total due" ended up nowhere near its dollar
  value. The fix: use `image_to_data()` for word-level bounding boxes,
  cluster words into rows by y-position, sort each row left-to-right by
  x-position — basically rebuilding what `pdfplumber` already gives you
  for free on a text-layer PDF. After that fix, the same OCR'd invoice
  parses cleanly and approves correctly. This is worth walking through
  live: it's a real bug, found by actually testing against a real
  (generated) scan, not a hypothetical one.
- **A blank field can silently swallow the next label if the regex is too
  loose.** Testing the missing-PO-reference case, a blank "PO reference:"
  field almost let the extractor capture the word "Payment" (from
  "Payment terms:", the very next label on the line) as if it were the PO
  reference. Fix: require the captured value to contain at least one
  digit - a real PO reference always does, an English label word never
  does. Small fix, but exactly the kind of gap that only shows up when
  you actually test the edge case instead of assuming the happy-path
  regex generalizes.
- **The UI is Flask + vanilla JS, deliberately, not React.** No npm, no
  build step, no second language toolchain to install on top of the
  Python one already working - `pip install flask` is the entire
  addition. `webapp.py` imports `run_pipeline()` directly from `app/`,
  so the web layer and the CLI (`run_demo.py`) call the exact same
  logic; nothing is reimplemented for the UI. The "live" stage-by-stage
  reveal is real data animated at a human-readable pace, not a fake
  delay - the pipeline actually finishes in milliseconds, so the reveal
  is paced deliberately for a person watching, the same way you'd narrate
  it slower than you'd read it yourself.

## Running it

```bash
pip install -r requirements.txt --break-system-packages
python3 generate_test_invoices.py     # (re)generates the test invoice(s)
python3 run_demo.py invoices/inv_happy_path.pdf
```

**Or, for the actual demo**, run the dashboard instead of the CLI:
```bash
python webapp.py
```
Then open http://127.0.0.1:5000. Same `run_pipeline()` underneath - the
web layer (`webapp.py`) is a thin Flask wrapper around it, with a
single-file HTML/CSS/JS frontend (no build step, no npm). Pick a sample
invoice or upload a real PDF, watch it process stage by stage, see it
land in the history table below. The CLI (`run_demo.py`) still works
too, for a quick check without opening a browser.

For the LLM extraction path (`use_llm_extraction=True` in `run_pipeline`),
set `ANTHROPIC_API_KEY` in your environment. The OCR fallback needs the
`tesseract` OCR engine installed as a system binary (not just the pip
package) - `apt install tesseract-ocr` on Debian/Ubuntu, `brew install
tesseract` on a Mac, or the installer at
https://github.com/UB-Mannheim/tesseract/wiki on Windows. (PDF pages are
rendered with PyMuPDF, a pure pip install with no other system
dependency - deliberately not `pdf2image`, which would also need
`poppler` installed and on PATH separately. One fewer system dependency
to explain during the live demo.)

## Known limitations (worth naming before someone else finds them)

- Qty sometimes comes back `null` on OCR'd invoices — an isolated
  single-digit value in an otherwise-blank column is genuinely hard for
  Tesseract to detect. Doesn't affect the decision (qty isn't
  decision-gating), but it's an honest gap, not a hidden one.
- Line-item descriptions can lose punctuation (e.g. a hyphen) on OCR'd
  text if a character's bounding box falls just outside the row-clustering
  tolerance. Cosmetic only — dollar amounts are unaffected.
- The vendor-name heuristic (`lines[0]`) and the regex-based extraction
  generally are both calibrated to this invoice format. A genuinely
  different vendor layout is exactly what `extract_fields_llm()` in
  `structure.py` exists for.

## Status / what's next

- [x] Core pipeline, tested end-to-end on the happy path
- [x] Duplicate detection (verified: resubmitting the same invoice gets rejected)
- [x] Edge case 1 — scanned invoice / OCR fallback (verified end-to-end;
      see the OCR design decision above)
- [x] Edge case 2 — missing PO reference / vendor+amount fallback match
      (verified end-to-end; see the regex design decision above)
- [x] Edge case 3 — amount over tolerance / flagged not rejected
      (verified end-to-end: 10.84% over a 5% tolerance -> FLAGGED)
- [x] Live-run-view + dashboard UI (`webapp.py` - Flask + single-file
      frontend, tested via Flask's test client: samples, upload,
      history, duplicate-rejection, and error paths all verified)
- [ ] Edge case 4 — split billing across two invoices on one PO
- [ ] Demo video + live-pitch rehearsal
