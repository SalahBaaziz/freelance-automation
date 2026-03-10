# processor.py
# ──────────────────────────────────────────────────────────────────────────
# Cleans and enriches the raw scraper output.
# This is where you add any client-specific logic
# (scoring, filtering, deduplication, data enrichment).
# ──────────────────────────────────────────────────────────────────────────

import pandas as pd
import logging

log = logging.getLogger(__name__)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """
    Basic cleaning:
    - Standardise phone numbers
    - Ensure all text fields are stripped
    - Fill empty strings consistently
    """
    if df.empty:
        return df

    text_cols = ["name", "phone", "email", "website", "address", "opening_hours"]
    for col in text_cols:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
            df[col] = df[col].replace({"nan": "", "None": ""})

    # Standardise phone: remove spaces and dashes for consistency
    if "phone" in df.columns:
        df["phone_clean"] = (
            df["phone"]
            .str.replace(r"[\s\-\(\)]", "", regex=True)
            .str.replace(r"^(\+44|0044)", "0", regex=True)
        )

    # Add http:// to websites that are missing it
    if "website" in df.columns:
        mask = df["website"].str.len() > 0
        df.loc[mask & ~df["website"].str.startswith("http"), "website"] = (
            "https://" + df.loc[mask & ~df["website"].str.startswith("http"), "website"]
        )

    log.info("Cleaning complete")
    return df


def enrich(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add derived columns that make the report more useful to the client.
    """
    if df.empty:
        return df

    # Lead quality score (0–100) based on data completeness
    # A lead with name + phone + email + website is more actionable
    def score(row):
        s = 0
        if row.get("phone", ""):  s += 35
        if row.get("email", ""):  s += 35
        if row.get("website", ""): s += 20
        if row.get("address", ""): s += 10
        return s

    df["lead_score"] = df.apply(score, axis=1)

    # Contactable flag — has at least phone or email
    df["contactable"] = (df["phone"].str.len() > 0) | (df["email"].str.len() > 0)

    # Has website flag
    df["has_website"] = df["website"].str.len() > 0

    # Sort best leads first
    df = df.sort_values("lead_score", ascending=False).reset_index(drop=True)
    df["rank"] = df.index + 1

    log.info(f"Enrichment complete. {df['contactable'].sum()} contactable leads")
    return df


def summarise(df: pd.DataFrame) -> dict:
    """
    Return a dict of headline stats for the PDF summary page.
    """
    if df.empty:
        return {}

    return {
        "total_leads"      : len(df),
        "contactable"      : int(df["contactable"].sum()),
        "with_email"       : int((df["email"].str.len() > 0).sum()),
        "with_phone"       : int((df["phone"].str.len() > 0).sum()),
        "with_website"     : int(df["has_website"].sum()),
        "avg_score"        : round(df["lead_score"].mean(), 1),
        "top_lead"         : df.iloc[0]["name"] if len(df) > 0 else "N/A",
        "top_lead_score"   : int(df.iloc[0]["lead_score"]) if len(df) > 0 else 0,
    }


def process(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """
    Full processing pipeline. Returns (enriched_df, summary_stats).
    """
    df = clean(df)
    df = enrich(df)
    stats = summarise(df)

    log.info(f"Processing summary: {stats}")
    return df, stats
