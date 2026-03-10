# scraper.py — Yorkshire Minibus & Private Hire
# ──────────────────────────────────────────────────────────────────────────
# Custom scraper covering ALL of Yorkshire using multiple Overpass queries:
#   1. amenity=taxi   (private hire, minicab offices)
#   2. name keyword searches (minibus, chauffeur, coach, executive, hire)
#   3. office=transport
# Covers: West Yorkshire, South Yorkshire, North Yorkshire, East Yorkshire
# ──────────────────────────────────────────────────────────────────────────

import requests
import pandas as pd
import time
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s")
log = logging.getLogger(__name__)

OVERPASS_URL = "https://overpass-api.de/api/interpreter"

# Yorkshire bounding box: (south, west, north, east)
# Covers all of West, South, North and East Yorkshire
YORKSHIRE_BBOX = (53.30, -2.65, 54.65, 0.10)

# Keywords to search in business names
NAME_KEYWORDS = [
    "minibus", "mini bus", "mini-bus",
    "chauffeur", "private hire", "private car",
    "executive", "airport transfer", "airport taxi",
    "coach hire", "coach travel", "wedding car",
    "school transport", "school minibus",
    "hotel transfer", "corporate travel",
]

# OSM tag-based queries
TAG_QUERIES = [
    ('amenity', 'taxi'),
    ('office', 'transport'),
    ('shop', 'travel_agency'),
]


def _bbox_str(bbox):
    s, w, n, e = bbox
    return f"{s},{w},{n},{e}"


def _query_by_tag(key: str, val: str, bbox: tuple) -> list[dict]:
    """Query Overpass for a specific tag within the Yorkshire bounding box."""
    bb = _bbox_str(bbox)
    query = f"""
    [out:json][timeout:60];
    (
      node["{key}"="{val}"]({bb});
      way["{key}"="{val}"]({bb});
    );
    out center tags;
    """
    try:
        resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=70)
        resp.raise_for_status()
        elements = resp.json().get("elements", [])
        log.info(f"  Tag [{key}={val}]: {len(elements)} results")
        return elements
    except Exception as e:
        log.warning(f"  Tag [{key}={val}] failed: {e}")
        return []


def _query_by_name_keyword(keyword: str, bbox: tuple) -> list[dict]:
    """Query Overpass for businesses whose name contains a keyword."""
    bb = _bbox_str(bbox)
    # Case-insensitive regex match on the name tag
    query = f"""
    [out:json][timeout:60];
    (
      node["name"~"{keyword}",i]({bb});
      way["name"~"{keyword}",i]({bb});
    );
    out center tags;
    """
    try:
        resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=70)
        resp.raise_for_status()
        elements = resp.json().get("elements", [])
        log.info(f"  Keyword [{keyword}]: {len(elements)} results")
        return elements
    except Exception as e:
        log.warning(f"  Keyword [{keyword}] failed: {e}")
        return []


def _parse_element(el: dict) -> dict:
    """Flatten one OSM element into a dict."""
    tags = el.get("tags", {})
    if el["type"] == "node":
        lat, lon = el.get("lat"), el.get("lon")
    else:
        center = el.get("center", {})
        lat, lon = center.get("lat"), center.get("lon")

    return {
        "name"          : tags.get("name", ""),
        "phone"         : tags.get("phone", tags.get("contact:phone",
                          tags.get("mobile", ""))),
        "email"         : tags.get("email", tags.get("contact:email", "")),
        "website"       : tags.get("website", tags.get("contact:website", "")),
        "address"       : " ".join(filter(None, [
                              tags.get("addr:housenumber", ""),
                              tags.get("addr:street", ""),
                              tags.get("addr:city", ""),
                              tags.get("addr:postcode", ""),
                          ])).strip(),
        "opening_hours" : tags.get("opening_hours", ""),
        "operator"      : tags.get("operator", ""),
        "description"   : tags.get("description", ""),
        "osm_type"      : tags.get("amenity",
                          tags.get("office",
                          tags.get("shop", ""))),
        "lat"           : lat,
        "lon"           : lon,
        "osm_id"        : el.get("id", ""),
    }


def _is_relevant(record: dict) -> bool:
    """
    Filter function: keep only records that are plausibly transport businesses.
    Removes obviously irrelevant results from keyword searches.
    """
    name = record.get("name", "").lower()
    osm_type = record.get("osm_type", "").lower()

    # Always keep taxi/transport amenity types
    if osm_type in ("taxi", "transport"):
        return True

    # For name-matched records, check the name makes transport sense
    transport_words = [
        "taxi", "cab", "minicab", "minibus", "coach", "bus", "chauffeur",
        "hire", "travel", "transfer", "transport", "executive", "airport",
        "wedding", "school", "private", "corporate", "limousine", "limo"
    ]
    return any(w in name for w in transport_words)


def scrape_leads(business_type: str, location: str, max_results: int = 500) -> pd.DataFrame:
    """
    Multi-strategy scrape of Yorkshire minibus & private hire services.
    Returns a deduplicated DataFrame.
    """
    log.info(f"Yorkshire Minibus Scrape — target: {max_results} leads")
    log.info(f"Bounding box: {YORKSHIRE_BBOX}")

    all_elements = []

    # Strategy 1: OSM tag queries
    log.info("Strategy 1: Tag-based queries")
    for key, val in TAG_QUERIES:
        elements = _query_by_tag(key, val, YORKSHIRE_BBOX)
        all_elements.extend(elements)
        time.sleep(2)  # polite delay between requests

    # Strategy 2: Name keyword searches (most productive for this use case)
    log.info("Strategy 2: Name keyword searches")
    for keyword in NAME_KEYWORDS:
        elements = _query_by_name_keyword(keyword, YORKSHIRE_BBOX)
        all_elements.extend(elements)
        time.sleep(1.5)

    log.info(f"Total raw elements collected: {len(all_elements)}")

    if not all_elements:
        log.warning("No results found.")
        return pd.DataFrame()

    # Parse all elements
    records = [_parse_element(el) for el in all_elements]

    # Build DataFrame
    df = pd.DataFrame(records)

    # Remove entries with no name
    df = df[df["name"].str.strip().str.len() > 0].copy()

    # Deduplicate by OSM ID first, then by name+address
    df = df.drop_duplicates(subset=["osm_id"])
    df = df.drop_duplicates(subset=["name", "address"])

    # Filter for relevance
    df = df[df.apply(_is_relevant, axis=1)].copy()

    # Cap at max_results
    df = df.head(max_results).reset_index(drop=True)

    log.info(f"Final clean leads: {len(df)}")
    return df
