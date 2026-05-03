#!/usr/bin/env python3
"""
web/app.py — Flask web interface for the lead-gen pipeline.
Run from the web/ folder:
    pip install flask
    python app.py
Then open http://localhost:5000
"""

import os
import sys
import json
import time
import uuid
import threading
import subprocess
from pathlib import Path

from flask import Flask, render_template, request, Response, jsonify, send_file, stream_with_context

# ── Root of the project (parent of web/) ─────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from run_pipeline import (
    SECTORS,
    write_config,
    write_scraper_standard,
    write_scraper_bbox,
    write_processor,
    write_reporter,
    write_emailer,
    write_main,
    write_requirements,
)

app = Flask(__name__)

# job_id -> {"logs": [str], "status": "running"|"done"|"error", "project": str, "excel": str, "pdf": str}
JOBS = {}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _scaffold_project(project_name, business_type, location, max_results,
                      strategy, bbox, name_keywords, tag_queries, relevance_words):
    d = ROOT / "clients" / project_name
    (d / "deliverables").mkdir(parents=True, exist_ok=True)

    excel_filename = f"{project_name}_leads.xlsx"
    pdf_filename   = f"{project_name}_summary.pdf"

    write_config(d, business_type, location, max_results,
                 excel_filename, pdf_filename,
                 False, "", "", "")

    if strategy == "bbox":
        write_scraper_bbox(d, bbox, name_keywords, tag_queries, relevance_words)
    else:
        write_scraper_standard(d)

    write_processor(d)
    write_reporter(d)
    write_emailer(d)
    write_main(d)
    write_requirements(d)

    return d, excel_filename, pdf_filename


def _run_job(job_id, project_dir):
    job = JOBS[job_id]
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    job["logs"].append("Installing dependencies (quiet)...")
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r",
         str(project_dir / "requirements.txt"), "-q"],
        capture_output=True, env=env,
    )
    job["logs"].append("Dependencies ready.\n")

    try:
        proc = subprocess.Popen(
            [sys.executable, "main.py"],
            cwd=str(project_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env=env,
        )
        for line in proc.stdout:
            job["logs"].append(line.rstrip())
        proc.wait()
        if proc.returncode != 0:
            job["status"] = "error"
        else:
            # Check files actually exist — pipeline exits cleanly with 0 even when no leads found
            excel_path = project_dir / "deliverables" / job["excel"]
            pdf_path   = project_dir / "deliverables" / job["pdf"]
            if excel_path.exists() and pdf_path.exists():
                job["status"] = "done"
            else:
                job["status"] = "empty"
    except Exception as e:
        job["logs"].append(f"ERROR: {e}")
        job["status"] = "error"


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/sectors")
def api_sectors():
    return jsonify(SECTORS)


@app.route("/api/run", methods=["POST"])
def api_run():
    data = request.json or {}

    business_type = data.get("business_type", "").strip()
    location      = data.get("location", "").strip()
    max_results   = int(data.get("max_results", 500))
    strategy      = data.get("strategy", "standard")

    if not business_type or not location:
        return jsonify({"error": "business_type and location are required"}), 400

    bbox           = None
    name_keywords  = []
    tag_queries    = []
    relevance_words = []

    if strategy == "bbox":
        try:
            bbox = (
                float(data["bbox_s"]),
                float(data["bbox_w"]),
                float(data["bbox_n"]),
                float(data["bbox_e"]),
            )
        except (KeyError, ValueError):
            return jsonify({"error": "Invalid bounding box coordinates"}), 400

        name_keywords   = [k.strip() for k in data.get("keywords", "").split(",") if k.strip()]
        relevance_words = [w.strip() for w in data.get("relevance", "").split(",") if w.strip()]
        for t in data.get("osm_tags", "").split(","):
            t = t.strip()
            if "=" in t:
                k, v = t.split("=", 1)
                tag_queries.append((k.strip(), v.strip()))

    location_slug = location.split(",")[0].strip().lower().replace(" ", "_")
    biz_slug      = business_type.strip().lower().replace(" ", "_")
    project_name  = f"{biz_slug}_{location_slug}"

    project_dir, excel_filename, pdf_filename = _scaffold_project(
        project_name, business_type, location, max_results,
        strategy, bbox, name_keywords, tag_queries, relevance_words,
    )

    job_id = str(uuid.uuid4())
    JOBS[job_id] = {
        "logs":    [],
        "status":  "running",
        "project": project_name,
        "excel":   excel_filename,
        "pdf":     pdf_filename,
    }

    threading.Thread(target=_run_job, args=(job_id, project_dir), daemon=True).start()

    return jsonify({"job_id": job_id, "project": project_name})


@app.route("/api/stream/<job_id>")
def api_stream(job_id):
    if job_id not in JOBS:
        return jsonify({"error": "Job not found"}), 404

    def generate():
        # Send a ping immediately so the browser confirms the connection
        yield f"data: {json.dumps({'ping': True})}\n\n"
        idx = 0
        try:
            while True:
                job = JOBS.get(job_id)
                if job is None:
                    yield f"data: {json.dumps({'status': 'error', 'project': '', 'excel': '', 'pdf': ''})}\n\n"
                    return
                while idx < len(job["logs"]):
                    yield f"data: {json.dumps({'log': job['logs'][idx]})}\n\n"
                    idx += 1
                if job["status"] != "running":
                    yield f"data: {json.dumps({'status': job['status'], 'project': job['project'], 'excel': job['excel'], 'pdf': job['pdf']})}\n\n"
                    return
                # Keepalive comment every poll cycle (prevents proxy/browser timeout)
                yield ": keepalive\n\n"
                time.sleep(0.25)
        except GeneratorExit:
            pass

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.route("/api/status/<job_id>")
def api_status(job_id):
    job = JOBS.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    return jsonify({
        "status":  job["status"],
        "project": job["project"],
        "excel":   job["excel"],
        "pdf":     job["pdf"],
        "logs":    job["logs"],
    })


@app.route("/api/projects")
def api_projects():
    clients_dir = ROOT / "clients"
    projects = []
    if clients_dir.exists():
        for p in sorted(clients_dir.iterdir()):
            if not p.is_dir():
                continue
            deliverables_dir = p / "deliverables"
            files = []
            if deliverables_dir.exists():
                files = [
                    f.name for f in deliverables_dir.iterdir()
                    if f.suffix in (".xlsx", ".pdf")
                    and not f.name.startswith("~$")   # filter Excel lock files
                ]
            projects.append({"name": p.name, "files": sorted(files)})
    return jsonify(projects)


@app.route("/download/<project>/<filename>")
def download(project, filename):
    if ".." in project or ".." in filename or "/" in project or "/" in filename:
        return "Forbidden", 403
    if filename.startswith("~$"):
        return "Forbidden", 403
    file_path = ROOT / "clients" / project / "deliverables" / filename
    if not file_path.exists():
        return "File not found", 404
    return send_file(file_path, as_attachment=True)


if __name__ == "__main__":
    print(f"\n  Lead-Gen Pipeline — Web UI")
    print(f"  Open http://localhost:8080\n")
    app.run(debug=False, port=8080, threaded=True)
