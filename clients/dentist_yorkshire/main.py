#!/usr/bin/env python3
# main.py
# ──────────────────────────────────────────────────────────────────────────
# Entry point. Run this file to execute the full pipeline:
#   scrape → process → generate Excel + PDF → (optionally) email
#
# Usage:
#   python main.py
#   python main.py --type "dentists" --location "Manchester, UK" --max 50
# ──────────────────────────────────────────────────────────────────────────

import argparse
import os
import sys
import logging
import schedule
import time
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

import config
from scraper   import scrape_leads
from processor import process
from reporter  import generate_excel, generate_pdf
from emailer   import send_report

# ── Logging setup ──────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("pipeline.log", encoding="utf-8"),
    ]
)
log = logging.getLogger(__name__)

# Load .env (for email credentials)
load_dotenv()


def run_pipeline(business_type: str, location: str, max_results: int):
    """
    Full pipeline: scrape → process → report → (email)
    """
    log.info("=" * 60)
    log.info(f"PIPELINE START — {business_type} in {location}")
    log.info("=" * 60)

    # ── Step 1: Scrape ────────────────────────────────────────────────────
    log.info("[1/4] Scraping leads...")
    df_raw = scrape_leads(business_type, location, max_results)

    if df_raw.empty:
        log.error("No leads found. Exiting.")
        return

    # ── Step 2: Process ───────────────────────────────────────────────────
    log.info("[2/4] Processing & enriching data...")
    df, stats = process(df_raw)
    log.info(f"       → {len(df)} clean leads | avg score {stats['avg_score']}/100")

    # ── Step 3: Generate reports ──────────────────────────────────────────
    log.info("[3/4] Generating reports...")
    output_dir = config.OUTPUT_FOLDER
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    excel_path = os.path.join(output_dir, config.EXCEL_FILENAME)
    pdf_path   = os.path.join(output_dir, config.PDF_FILENAME)

    generate_excel(df, stats, excel_path, business_type, location)
    generate_pdf(df, stats, pdf_path, business_type, location)

    log.info(f"       → Excel: {excel_path}")
    log.info(f"       → PDF  : {pdf_path}")

    # ── Step 4: Email (optional) ──────────────────────────────────────────
    if config.SEND_EMAIL and config.EMAIL_TO:
        log.info("[4/4] Sending email...")
        send_report(
            to_email      = config.EMAIL_TO,
            subject       = config.EMAIL_SUBJECT,
            business_type = business_type,
            location      = location,
            stats         = stats,
            attachments   = [excel_path, pdf_path],
            from_email    = config.EMAIL_FROM,
        )
    else:
        log.info("[4/4] Email skipped (SEND_EMAIL=False in config.py)")

    log.info("=" * 60)
    log.info(f"PIPELINE COMPLETE — outputs in ./{output_dir}/")
    log.info("=" * 60)
    return df, stats


def main():
    parser = argparse.ArgumentParser(description="Lead scraper + report generator")
    parser.add_argument("--type",     default=config.BUSINESS_TYPE, help="Business type to search")
    parser.add_argument("--location", default=config.LOCATION,      help="Location to search in")
    parser.add_argument("--max",      default=config.MAX_RESULTS, type=int, help="Max results")
    parser.add_argument("--schedule", action="store_true", help="Run on schedule (see config.py)")
    args = parser.parse_args()

    if args.schedule or config.SCHEDULE_ENABLED:
        # Scheduled mode: runs the pipeline automatically on a recurring basis
        log.info(f"Scheduled mode: every {config.SCHEDULE_DAY} at {config.SCHEDULE_TIME}")

        def job():
            run_pipeline(args.type, args.location, args.max)

        getattr(schedule.every(), config.SCHEDULE_DAY).at(config.SCHEDULE_TIME).do(job)

        log.info("Scheduler running. Press Ctrl+C to stop.")
        while True:
            schedule.run_pending()
            time.sleep(60)
    else:
        # One-off mode: run immediately and exit
        run_pipeline(args.type, args.location, args.max)


if __name__ == "__main__":
    main()
