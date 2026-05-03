#!/usr/bin/env python3
# main.py — pipeline entry point
import os
import sys
import logging
from pathlib import Path
from dotenv import load_dotenv

import config
from scraper   import scrape_leads
from processor import process
from reporter  import generate_excel, generate_pdf
from emailer   import send_report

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
load_dotenv()


def run_pipeline():
    log.info("=" * 60)
    log.info(f"PIPELINE START — {config.BUSINESS_TYPE} in {config.LOCATION}")
    log.info("=" * 60)

    log.info("[1/4] Scraping leads...")
    df_raw = scrape_leads(config.BUSINESS_TYPE, config.LOCATION, config.MAX_RESULTS)
    if df_raw.empty:
        log.error("No leads found. Exiting.")
        return

    log.info("[2/4] Processing & enriching data...")
    df, stats = process(df_raw)
    log.info(f"       → {len(df)} clean leads | avg score {stats.get('avg_score', 0)}/100")

    log.info("[3/4] Generating reports...")
    Path(config.OUTPUT_FOLDER).mkdir(parents=True, exist_ok=True)
    excel_path = os.path.join(config.OUTPUT_FOLDER, config.EXCEL_FILENAME)
    pdf_path   = os.path.join(config.OUTPUT_FOLDER, config.PDF_FILENAME)
    generate_excel(df, stats, excel_path, config.BUSINESS_TYPE, config.LOCATION)
    generate_pdf(df, stats, pdf_path, config.BUSINESS_TYPE, config.LOCATION)
    log.info(f"       → Excel: {excel_path}")
    log.info(f"       → PDF  : {pdf_path}")

    if config.SEND_EMAIL and config.EMAIL_TO:
        log.info("[4/4] Sending email...")
        send_report(
            to_email      = config.EMAIL_TO,
            subject       = config.EMAIL_SUBJECT,
            business_type = config.BUSINESS_TYPE,
            location      = config.LOCATION,
            stats         = stats,
            attachments   = [excel_path, pdf_path],
            from_email    = config.EMAIL_FROM,
        )
    else:
        log.info("[4/4] Email skipped (SEND_EMAIL=False)")

    log.info("=" * 60)
    log.info(f"PIPELINE COMPLETE — outputs in ./{config.OUTPUT_FOLDER}/")
    log.info("=" * 60)


if __name__ == "__main__":
    run_pipeline()
