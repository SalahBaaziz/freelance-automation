"""
Data cleaning, enrichment, and scoring.
Scoring weights: email (45) + phone (30) + website (15) + address (10) = 100
"""

import re
import pandas as pd


def _clean_phone(phone: str) -> str:
    if not phone:
        return ""
    cleaned = re.sub(r"[^\d+]", "", phone)
    # UK number normalisation
    if cleaned.startswith("0044"):
        cleaned = "+44" + cleaned[4:]
    if cleaned.startswith("44") and not cleaned.startswith("+"):
        cleaned = "+44" + cleaned[2:]
    if cleaned.startswith("0") and not cleaned.startswith("00"):
        cleaned = "+44" + cleaned[1:]
    return cleaned if len(cleaned) >= 7 else ""


def _clean_url(url: str) -> str:
    if not url:
        return ""
    url = url.strip()
    if url and not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def _score(row: pd.Series) -> int:
    score = 0
    if row.get("email"):
        score += 45
    if row.get("phone"):
        score += 30
    if row.get("website"):
        score += 15
    if row.get("address"):
        score += 10
    return score


def process(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """
    Clean and enrich the raw DataFrame.
    Returns (enriched_df, stats_dict).
    """
    if df.empty:
        return df, {}

    df = df.copy()

    # --- Clean ---
    for col in ["name", "email", "phone", "website", "address", "postcode", "opening_hours"]:
        if col in df.columns:
            df[col] = df[col].fillna("").astype(str).str.strip()

    df["phone"]   = df["phone"].apply(_clean_phone)
    df["website"] = df["website"].apply(_clean_url)
    df["email"]   = df["email"].str.lower().str.strip()

    # --- Enrich ---
    df["lead_score"]   = df.apply(_score, axis=1)
    df["has_email"]    = df["email"] != ""
    df["has_phone"]    = df["phone"] != ""
    df["has_website"]  = df["website"] != ""
    df["contactable"]  = df["has_email"] | df["has_phone"]

    # Sort: email first, then by score
    df = df.sort_values(
        ["has_email", "lead_score"],
        ascending=[False, False],
    ).reset_index(drop=True)

    df["rank"] = df.index + 1

    # --- Stats ---
    stats = {
        "total":          len(df),
        "with_email":     int(df["has_email"].sum()),
        "with_phone":     int(df["has_phone"].sum()),
        "with_website":   int(df["has_website"].sum()),
        "contactable":    int(df["contactable"].sum()),
        "avg_score":      round(df["lead_score"].mean(), 1),
        "top_score":      int(df["lead_score"].max()),
        "email_rate_pct": round(100 * df["has_email"].mean(), 1),
    }

    return df, stats
