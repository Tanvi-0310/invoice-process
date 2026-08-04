"""
Invoice ledger - UI/dashboard on top of the existing pipeline. Single
Flask file, single HTML string, no build step - `pip install flask` is
the only new dependency. Imports run_pipeline() straight from app/, the
same function run_demo.py calls, so there's one place the logic lives.

Run with:  python webapp.py
Then open: http://127.0.0.1:5000
"""
import os
import sys
import json

from flask import Flask, request, jsonify

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.pipeline import run_pipeline, PROCESSED_PATH, BASE_DIR  # noqa: E402
from app.match import load_processed_invoices  # noqa: E402

app = Flask(__name__)

SAMPLE_INVOICES = [
    {
        "filename": "inv_happy_path.pdf",
        "label": "Happy path - Acme",
        "hint": "Clean PDF, exact PO match",
    },
    {
        "filename": "inv_scanned_bluepeak.pdf",
        "label": "Scanned - Bluepeak",
        "hint": "No text layer, falls back to OCR",
    },
    {
        "filename": "inv_missing_po_meridian.pdf",
        "label": "Missing PO ref - Meridian",
        "hint": "Matched by vendor + amount instead",
    },
    {
        "filename": "inv_over_tolerance_nordholm.pdf",
        "label": "Over tolerance - Nordholm",
        "hint": "Flagged, not rejected",
    },
]

UPLOAD_DIR = os.path.join(BASE_DIR, "invoices", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


@app.route("/")
def index():
    return HTML_PAGE


@app.route("/api/samples")
def samples():
    return jsonify(SAMPLE_INVOICES)


@app.route("/api/history")
def history():
    records = load_processed_invoices(PROCESSED_PATH)
    for i, r in enumerate(records):
        r["entry_no"] = i + 1
    records.sort(key=lambda r: r.get("timestamp", ""), reverse=True)
    return jsonify(records)


@app.route("/api/reset", methods=["POST"])
def reset():
    with open(PROCESSED_PATH, "w") as f:
        json.dump([], f)
    return jsonify({"status": "cleared"})


@app.route("/api/run", methods=["POST"])
def run():
    try:
        uploaded = request.files.get("file")
        if uploaded and uploaded.filename:
            if not uploaded.filename.lower().endswith(".pdf"):
                return jsonify({"error": "Please upload a .pdf file."}), 400
            safe_name = os.path.basename(uploaded.filename)
            path = os.path.join(UPLOAD_DIR, safe_name)
            uploaded.save(path)
        else:
            sample = request.form.get("sample")
            if not sample:
                return jsonify({"error": "No file or sample provided."}), 400
            path = os.path.join(BASE_DIR, "invoices", sample)
            if not os.path.exists(path):
                return jsonify({"error": f"Sample not found: {sample}"}), 404

        record = run_pipeline(path)
        return jsonify(record)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Invoice ledger</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,400;8..60,600;8..60,700&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root {
  --paper: #F4F6F3;
  --card: #FFFFFF;
  --line: #DBE1D8;
  --ink: #1B2420;
  --ink-soft: #57635C;
  --margin-rule: #A33B2E;
  --accent: #2E3A46;
  --accent-soft: #EDF0EC;
  --approved: #1F6E43;
  --flagged: #A6650B;
  --rejected: #A3271F;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font-family: 'IBM Plex Sans', sans-serif;
  line-height: 1.55;
  font-size: 15px;
}
.page {
  max-width: 900px;
  margin: 0 auto;
  padding: 40px 32px 80px 60px;
  position: relative;
}
.page::before {
  content: '';
  position: absolute;
  left: 28px;
  top: 8px;
  bottom: 40px;
  width: 2px;
  background: var(--margin-rule);
  opacity: 0.5;
}
.ledger-header h1 {
  font-family: 'Source Serif 4', serif;
  font-weight: 600;
  font-size: 34px;
  margin: 0 0 4px;
  letter-spacing: -0.01em;
}
.subtitle {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 12px;
  color: var(--ink-soft);
  text-transform: uppercase;
  letter-spacing: 0.08em;
  margin: 0 0 32px;
}
.card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 3px;
  padding: 24px 28px;
  margin-bottom: 24px;
}
.card h2 {
  font-family: 'Source Serif 4', serif;
  font-weight: 600;
  font-size: 19px;
  margin: 0 0 18px;
  display: flex;
  align-items: baseline;
  gap: 10px;
}
.entry-mark {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 12px;
  color: #fff;
  background: var(--accent);
  width: 20px;
  height: 20px;
  border-radius: 3px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.sample-row { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 18px; }
.sample-btn {
  border: 1px solid var(--line);
  background: var(--accent-soft);
  border-radius: 3px;
  padding: 10px 14px;
  text-align: left;
  cursor: pointer;
  font-family: 'IBM Plex Sans', sans-serif;
  min-width: 180px;
  transition: border-color 0.15s ease;
}
.sample-btn:hover { border-color: var(--accent); }
.sample-btn.selected { border-color: var(--accent); background: #fff; box-shadow: inset 0 0 0 1px var(--accent); }
.sample-btn .name { font-weight: 600; font-size: 13px; display: block; }
.sample-btn .hint { font-size: 11px; color: var(--ink-soft); display: block; margin-top: 2px; }
.upload-row { display: flex; align-items: center; gap: 12px; padding: 14px 0; border-top: 1px dashed var(--line); margin-bottom: 18px; }
.upload-label { font-size: 13px; color: var(--ink-soft); }
.btn-primary {
  font-family: 'IBM Plex Sans', sans-serif;
  font-weight: 600;
  font-size: 14px;
  background: var(--accent);
  color: #fff;
  border: none;
  border-radius: 3px;
  padding: 11px 22px;
  cursor: pointer;
}
.btn-primary:disabled { background: var(--line); color: var(--ink-soft); cursor: not-allowed; }
.btn-ghost {
  font-family: 'IBM Plex Sans', sans-serif;
  font-size: 12px;
  background: transparent;
  color: var(--ink-soft);
  border: 1px solid var(--line);
  border-radius: 3px;
  padding: 6px 12px;
  cursor: pointer;
}
.btn-ghost:hover { border-color: var(--rejected); color: var(--rejected); }
.hint { font-size: 12px; color: var(--ink-soft); margin: 10px 0 0; }
.empty-state { font-size: 13px; color: var(--ink-soft); font-style: italic; padding: 12px 0; }
.stage-list { list-style: none; margin: 0; padding: 0; }
.stage-list li {
  display: grid;
  grid-template-columns: 28px 150px 1fr 90px;
  gap: 12px;
  align-items: baseline;
  padding: 10px 0;
  border-bottom: 1px solid var(--line);
  opacity: 0;
  transform: translateY(4px);
  transition: opacity 0.35s ease, transform 0.35s ease;
}
.stage-list li.shown { opacity: 1; transform: translateY(0); }
.stage-list li .num { font-family: 'IBM Plex Mono', monospace; color: var(--ink-soft); font-size: 12px; }
.stage-list li .name { font-weight: 600; font-size: 13px; }
.stage-list li .detail { font-family: 'IBM Plex Mono', monospace; font-size: 12px; color: var(--ink-soft); }
.stage-list li .status { font-family: 'IBM Plex Mono', monospace; font-size: 11px; text-align: right; font-weight: 600; }
.status-ok { color: var(--approved); }
.status-warning { color: var(--flagged); }
.status-approved { color: var(--approved); }
.status-flagged { color: var(--flagged); }
.status-rejected { color: var(--rejected); }
.reasons-block { margin-top: 16px; }
.reasons-block h3 { font-family: 'IBM Plex Mono', monospace; font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--ink-soft); margin: 0 0 8px; }
.reasons-block ul { margin: 0; padding-left: 18px; font-size: 13px; }
.reasons-block li { margin-bottom: 4px; }
.stamp-wrap { margin-top: 20px; padding-top: 16px; border-top: 1px dashed var(--line); }
.stamp {
  display: inline-block;
  font-family: 'IBM Plex Mono', monospace;
  font-weight: 700;
  font-size: 24px;
  letter-spacing: 0.14em;
  padding: 10px 26px;
  border: 3px solid currentColor;
  border-radius: 4px;
  transform: rotate(-3deg);
}
.stamp.approved { color: var(--approved); }
.stamp.flagged { color: var(--flagged); }
.stamp.rejected { color: var(--rejected); }
.history-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 18px; }
.history-head h2 { margin-bottom: 0; }
.ledger-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.ledger-table th {
  text-align: left;
  font-family: 'IBM Plex Mono', monospace;
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-soft);
  border-bottom: 1px solid var(--ink);
  padding: 0 8px 8px 0;
}
.ledger-table td { padding: 10px 8px 10px 0; border-bottom: 1px solid var(--line); vertical-align: top; }
.ledger-table tbody tr { cursor: pointer; }
.ledger-table tbody tr:hover { background: var(--accent-soft); }
.ledger-table .num, .ledger-table .amount { font-family: 'IBM Plex Mono', monospace; }
.ledger-table .amount { text-align: right; }
.badge { display: inline-block; font-family: 'IBM Plex Mono', monospace; font-size: 10px; font-weight: 600; letter-spacing: 0.05em; padding: 3px 8px; border-radius: 2px; text-transform: uppercase; }
.badge.approved { background: #E6F1EA; color: var(--approved); }
.badge.flagged { background: #FBF0DF; color: var(--flagged); }
.badge.rejected { background: #FAE7E5; color: var(--rejected); }
.detail-row td { background: var(--accent-soft); font-size: 12px; padding: 12px 14px; }
.detail-row ul { margin: 0; padding-left: 16px; }
@media (max-width: 640px) {
  .page { padding: 28px 16px 60px 40px; }
  .page::before { left: 18px; }
  .stage-list li { grid-template-columns: 20px 1fr; }
  .stage-list li .detail, .stage-list li .status { grid-column: 2; }
}
@media (prefers-reduced-motion: reduce) {
  .stage-list li { transition: none; opacity: 1; transform: none; }
}
</style>
</head>
<body>
<div class="page">

  <header class="ledger-header">
    <h1>Invoice ledger</h1>
    <p class="subtitle">AP automation - invoice processing, PS-1</p>
  </header>

  <section class="card" id="run-section">
    <h2><span class="entry-mark">A</span> Run an invoice</h2>
    <div class="sample-row" id="sample-buttons"></div>
    <div class="upload-row">
      <label class="upload-label" for="file-input">Or upload your own PDF</label>
      <input type="file" id="file-input" accept="application/pdf">
    </div>
    <button id="run-btn" class="btn-primary" disabled>Run this invoice</button>
    <p class="hint" id="run-hint">Choose a sample above, or upload a PDF, to enable this.</p>
  </section>

  <section class="card" id="live-section">
    <h2><span class="entry-mark">B</span> Live run</h2>
    <div id="live-empty" class="empty-state">Run an invoice above to see each stage execute here.</div>
    <ol class="stage-list" id="stage-list"></ol>
    <div id="reasons-block" class="reasons-block" style="display:none">
      <h3>Reasoning</h3>
      <ul id="reasons-list"></ul>
    </div>
    <div id="stamp-wrap" class="stamp-wrap" style="display:none">
      <div id="stamp" class="stamp"></div>
    </div>
  </section>

  <section class="card" id="history-section">
    <div class="history-head">
      <h2><span class="entry-mark">C</span> Ledger history</h2>
      <button id="clear-btn" class="btn-ghost" type="button">Clear history</button>
    </div>
    <div id="history-empty" class="empty-state">No runs yet - the first one you run above will show up here.</div>
    <table class="ledger-table" id="history-table" style="display:none">
      <thead>
        <tr><th>#</th><th>Date</th><th>File</th><th>Vendor</th><th>Decision</th><th>Total</th><th>PO</th></tr>
      </thead>
      <tbody id="history-body"></tbody>
    </table>
  </section>

</div>

<script>
var sampleContainer = document.getElementById('sample-buttons');
var fileInput = document.getElementById('file-input');
var runBtn = document.getElementById('run-btn');
var runHint = document.getElementById('run-hint');
var liveEmpty = document.getElementById('live-empty');
var stageList = document.getElementById('stage-list');
var reasonsBlock = document.getElementById('reasons-block');
var reasonsList = document.getElementById('reasons-list');
var stampWrap = document.getElementById('stamp-wrap');
var stampEl = document.getElementById('stamp');
var historyEmpty = document.getElementById('history-empty');
var historyTable = document.getElementById('history-table');
var historyBody = document.getElementById('history-body');
var clearBtn = document.getElementById('clear-btn');

var selectedSample = null;

function sleep(ms) { return new Promise(function (resolve) { setTimeout(resolve, ms); }); }

async function loadSamples() {
  var res = await fetch('/api/samples');
  var samples = await res.json();
  sampleContainer.innerHTML = '';
  samples.forEach(function (s) {
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'sample-btn';
    btn.innerHTML = '<span class="name">' + s.label + '</span><span class="hint">' + s.hint + '</span>';
    btn.addEventListener('click', function () {
      selectedSample = s.filename;
      fileInput.value = '';
      document.querySelectorAll('.sample-btn').forEach(function (b) { b.classList.remove('selected'); });
      btn.classList.add('selected');
      updateRunButton();
    });
    sampleContainer.appendChild(btn);
  });
}

function updateRunButton() {
  var hasFile = fileInput.files && fileInput.files.length > 0;
  var ready = hasFile || selectedSample;
  runBtn.disabled = !ready;
  runHint.textContent = ready ? 'Ready to run.' : 'Choose a sample above, or upload a PDF, to enable this.';
}

fileInput.addEventListener('change', function () {
  if (fileInput.files.length > 0) {
    selectedSample = null;
    document.querySelectorAll('.sample-btn').forEach(function (b) { b.classList.remove('selected'); });
  }
  updateRunButton();
});

function statusClass(stage) {
  if (stage.stage === 'decide') return 'status-' + stage.status;
  return stage.status === 'ok' ? 'status-ok' : 'status-warning';
}

function detailText(detail) {
  if (Array.isArray(detail)) return detail.join('; ');
  return detail;
}

async function revealStages(stages) {
  stageList.innerHTML = '';
  for (var i = 0; i < stages.length; i++) {
    var stage = stages[i];
    var li = document.createElement('li');
    li.innerHTML =
      '<span class="num">' + String(i + 1).padStart(2, '0') + '</span>' +
      '<span class="name">' + stage.stage + '</span>' +
      '<span class="detail">' + detailText(stage.detail) + '</span>' +
      '<span class="status ' + statusClass(stage) + '">' + stage.status.toUpperCase() + '</span>';
    stageList.appendChild(li);
    await sleep(30);
    li.classList.add('shown');
    await sleep(420);
  }
}

async function runInvoice() {
  runBtn.disabled = true;
  runHint.textContent = 'Running...';
  liveEmpty.style.display = 'none';
  reasonsBlock.style.display = 'none';
  stampWrap.style.display = 'none';
  stageList.innerHTML = '';

  var formData = new FormData();
  if (fileInput.files && fileInput.files.length > 0) {
    formData.append('file', fileInput.files[0]);
  } else if (selectedSample) {
    formData.append('sample', selectedSample);
  } else {
    return;
  }

  try {
    var res = await fetch('/api/run', { method: 'POST', body: formData });
    var data = await res.json();
    if (!res.ok) { throw new Error(data.error || 'Run failed'); }

    await revealStages(data.stages);

    reasonsList.innerHTML = '';
    data.reasons.forEach(function (r) {
      var li = document.createElement('li');
      li.textContent = r;
      reasonsList.appendChild(li);
    });
    reasonsBlock.style.display = 'block';

    stampEl.textContent = data.decision.toUpperCase();
    stampEl.className = 'stamp ' + data.decision;
    stampWrap.style.display = 'block';

    await loadHistory();
  } catch (err) {
    liveEmpty.style.display = 'block';
    liveEmpty.textContent = 'Something went wrong: ' + err.message;
  } finally {
    runHint.textContent = 'Ready to run.';
    updateRunButton();
  }
}

runBtn.addEventListener('click', runInvoice);

function fmtMoney(n) {
  if (n === null || n === undefined) return '-';
  return '$' + n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function fmtDate(iso) {
  if (!iso) return '-';
  return iso.slice(0, 10);
}

async function loadHistory() {
  var res = await fetch('/api/history');
  var records = await res.json();
  if (records.length === 0) {
    historyEmpty.style.display = 'block';
    historyTable.style.display = 'none';
    return;
  }
  historyEmpty.style.display = 'none';
  historyTable.style.display = 'table';
  historyBody.innerHTML = '';
  records.forEach(function (r) {
    var tr = document.createElement('tr');
    tr.innerHTML =
      '<td class="num">' + String(r.entry_no).padStart(2, '0') + '</td>' +
      '<td>' + fmtDate(r.timestamp) + '</td>' +
      '<td>' + r.file_name + '</td>' +
      '<td>' + (r.vendor_name_raw || '-') + '</td>' +
      '<td><span class="badge ' + r.decision + '">' + r.decision + '</span></td>' +
      '<td class="amount">' + fmtMoney(r.total) + '</td>' +
      '<td class="num">' + (r.po_number || '-') + '</td>';
    tr.addEventListener('click', function () {
      var existing = tr.nextElementSibling;
      if (existing && existing.classList.contains('detail-row')) {
        existing.remove();
        return;
      }
      document.querySelectorAll('.detail-row').forEach(function (d) { d.remove(); });
      var detailTr = document.createElement('tr');
      detailTr.className = 'detail-row';
      var td = document.createElement('td');
      td.colSpan = 7;
      var ul = document.createElement('ul');
      (r.reasons || []).forEach(function (reason) {
        var li = document.createElement('li');
        li.textContent = reason;
        ul.appendChild(li);
      });
      td.appendChild(ul);
      detailTr.appendChild(td);
      tr.after(detailTr);
    });
    historyBody.appendChild(tr);
  });
}

clearBtn.addEventListener('click', async function () {
  if (!confirm('Clear all run history? This cannot be undone.')) return;
  await fetch('/api/reset', { method: 'POST' });
  await loadHistory();
});

loadSamples();
loadHistory();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    print("Invoice ledger running at http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=True)
