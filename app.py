"""
LeadScraper — main Flask application.
Single entry point: python app.py
"""

import json
import logging
import os
import queue
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request, send_file

# Make pipeline importable regardless of working directory
BASE_DIR = Path(__file__).parent
sys.path.insert(0, str(BASE_DIR))

from pipeline.scraper   import scrape
from pipeline.processor import process
from pipeline.reporter  import generate_excel, generate_pdf

# ------------------------------------------------------------------ #
# App setup                                                            #
# ------------------------------------------------------------------ #

RESULTS_DIR = BASE_DIR / "results"
RESULTS_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

app = Flask(__name__, template_folder="templates")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

# In-memory job store: job_id → {status, logs_q, result}
JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()


# ------------------------------------------------------------------ #
# Pipeline runner (background thread)                                  #
# ------------------------------------------------------------------ #

def _run_pipeline(job_id: str, query: str, location: str, max_results: int):
    job = JOBS[job_id]
    logs_q: queue.Queue = job["logs_q"]

    def log(msg: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] {msg}"
        logs_q.put({"type": "log", "text": line})
        logger.info(f"[{job_id[:8]}] {msg}")

    def stat(key: str, value):
        logs_q.put({"type": "stat", "key": key, "value": value})

    try:
        job["status"] = "running"
        log(f"Starting: '{query}' in '{location}' (max {max_results})")

        # ── Step 1: Scrape ──────────────────────────────────────────
        logs_q.put({"type": "step", "step": 1})
        log("Step 1/3 — Finding businesses...")

        def scrape_log(msg):
            log(msg)
            # Parse counts from log lines to update live stats
            if "businesses |" in msg:
                try:
                    parts = msg.split("|")
                    total = int(parts[0].strip().split()[-2])
                    emails = int(parts[1].strip().split()[0])
                    phones = int(parts[2].strip().split()[0])
                    stat("total", total)
                    stat("emails", emails)
                    stat("phones", phones)
                except Exception:
                    pass
            elif "found" in msg.lower() and "→" in msg:
                try:
                    count = int(msg.split("→")[1].strip().split()[0])
                    stat("found_raw", count)
                except Exception:
                    pass
            elif "Email scan:" in msg:
                try:
                    found = int(msg.split("emails found")[0].split()[-2])
                    stat("emails", found)
                except Exception:
                    pass

        df = scrape(query, location, max_results, log=scrape_log)

        if df.empty:
            job["status"] = "error"
            log("No results found. Check your query and location.")
            logs_q.put({"type": "done", "status": "error"})
            return

        stat("total", len(df))

        # ── Step 2: Process ─────────────────────────────────────────
        logs_q.put({"type": "step", "step": 2})
        log("Step 2/3 — Processing and scoring leads...")

        df, stats = process(df)

        stat("total",     stats["total"])
        stat("emails",    stats["with_email"])
        stat("phones",    stats["with_phone"])
        stat("websites",  stats["with_website"])
        stat("email_pct", stats["email_rate_pct"])

        log(f"Scoring complete — avg score: {stats['avg_score']} | email rate: {stats['email_rate_pct']}%")

        # ── Step 3: Reports ─────────────────────────────────────────
        logs_q.put({"type": "step", "step": 3})
        log("Step 3/3 — Generating Excel and PDF reports...")

        slug = f"{query.lower().replace(' ', '_')}_{location.lower().replace(' ', '_').replace(',', '')}_{job_id[:8]}"
        out_dir = RESULTS_DIR / slug
        out_dir.mkdir(parents=True, exist_ok=True)

        xlsx_path = str(out_dir / "leads.xlsx")
        pdf_path  = str(out_dir / "report.pdf")

        generate_excel(df, stats, xlsx_path)
        log(f"Excel saved: leads.xlsx ({len(df)} rows)")

        generate_pdf(df, stats, query, location, pdf_path)
        log(f"PDF saved: report.pdf")

        # Preview rows for UI table
        preview_cols = ["rank", "name", "email", "phone", "website", "address", "lead_score"]
        preview = df[preview_cols].head(20).fillna("").to_dict(orient="records")

        job["status"] = "done"
        job["result"] = {
            "stats":   stats,
            "preview": preview,
            "slug":    slug,
            "xlsx":    f"{slug}/leads.xlsx",
            "pdf":     f"{slug}/report.pdf",
        }

        log(f"All done! {stats['total']} leads · {stats['with_email']} emails · {stats['email_rate_pct']}% email rate")
        logs_q.put({"type": "done", "status": "done", "result": job["result"]})

    except Exception as e:
        logger.exception(f"Pipeline error for job {job_id}")
        job["status"] = "error"
        logs_q.put({"type": "log",  "text": f"ERROR: {e}"})
        logs_q.put({"type": "done", "status": "error"})


# ------------------------------------------------------------------ #
# Routes                                                               #
# ------------------------------------------------------------------ #

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/run", methods=["POST"])
def api_run():
    data = request.get_json(silent=True) or {}
    query       = str(data.get("query", "")).strip()
    location    = str(data.get("location", "")).strip()
    max_results = int(data.get("max_results", 300))

    if not query or not location:
        return jsonify({"error": "query and location are required"}), 400

    max_results = max(10, min(max_results, 2000))

    job_id = str(uuid.uuid4())
    with JOBS_LOCK:
        JOBS[job_id] = {
            "status":  "queued",
            "logs_q":  queue.Queue(),
            "result":  None,
            "query":   query,
            "location": location,
        }

    thread = threading.Thread(
        target=_run_pipeline,
        args=(job_id, query, location, max_results),
        daemon=True,
    )
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/api/stream/<job_id>")
def api_stream(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    def generate():
        q: queue.Queue = job["logs_q"]
        while True:
            try:
                msg = q.get(timeout=30)
                yield f"data: {json.dumps(msg)}\n\n"
                if msg.get("type") == "done":
                    break
            except queue.Empty:
                # Keepalive
                yield ": keepalive\n\n"

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.route("/api/status/<job_id>")
def api_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        return jsonify({"error": "not found"}), 404
    return jsonify({
        "status": job["status"],
        "result": job.get("result"),
    })


@app.route("/api/results")
def api_results():
    """List all past result folders."""
    results = []
    if RESULTS_DIR.exists():
        for folder in sorted(RESULTS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if folder.is_dir():
                files = []
                for f in folder.iterdir():
                    if f.suffix in (".xlsx", ".pdf"):
                        files.append({"name": f.name, "path": f"{folder.name}/{f.name}"})
                if files:
                    results.append({"folder": folder.name, "files": files})
    return jsonify(results)


@app.route("/download/<path:filepath>")
def download(filepath: str):
    full = RESULTS_DIR / filepath
    if not full.exists() or not full.is_file():
        return jsonify({"error": "File not found"}), 404
    # Security: ensure path is inside RESULTS_DIR
    try:
        full.resolve().relative_to(RESULTS_DIR.resolve())
    except ValueError:
        return jsonify({"error": "Forbidden"}), 403
    return send_file(str(full), as_attachment=True)


# ------------------------------------------------------------------ #
# Dev server                                                           #
# ------------------------------------------------------------------ #

if __name__ == "__main__":
    print("\n  LeadScraper is running at http://localhost:8080\n")
    app.run(debug=False, host="0.0.0.0", port=8080, threaded=True)
