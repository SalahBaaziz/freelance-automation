# scraper.py
# ──────────────────────────────────────────────────────────────────────────
# Fetches business leads from a public data source.
#
# THIS EXAMPLE uses the free OpenStreetMap / Overpass API — no API key needed,
# no scraping ToS violations, works for any business type + location.
#
# For real client jobs you would swap this function out for:
#   - A different API (Google Places, Yelp, etc.)
#   - A BeautifulSoup scraper for a specific website
#   - Reading from their spreadsheet / CRM export
# Everything else (processor, reporter, emailer) stays identical.
# ──────────────────────────────────────────────────────────────────────────

import requests
import pandas as pd
import time
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s")
log = logging.getLogger(__name__)

# ── OpenStreetMap amenity tags that map to common business types ──────────
AMENITY_MAP = {
    "estate agents"   : "shop=estate_agent",
    "restaurants"     : "amenity=restaurant",
    "cafes"           : "amenity=cafe",
    "dentists"        : "amenity=dentist",
    "gyms"            : "leisure=fitness_centre",
    "accountants"     : "office=accountant",
    "solicitors"      : "office=lawyer",
    "hairdressers"    : "shop=hairdresser",
    "pharmacies"      : "amenity=pharmacy",
    "hotels"          : "tourism=hotel",
}

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def _geocode_location(location: str) -> tuple[float, float, float]:
    """
    Turn a location string into (lat, lon, radius_metres) using Nominatim.
    Returns a bounding box centre + 10km radius by default.
    """
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": location, "format": "json", "limit": 1}
    headers = {"User-Agent": "FreelanceLeadScraper/1.0"}

    resp = requests.get(url, params=params, headers=headers, timeout=10)
    resp.raise_for_status()
    results = resp.json()

    if not results:
        raise ValueError(f"Could not geocode location: '{location}'")

    lat = float(results[0]["lat"])
    lon = float(results[0]["lon"])
    log.info(f"Geocoded '{location}' → ({lat:.4f}, {lon:.4f})")
    return lat, lon, 100_000   # 100km radius


def _build_overpass_query(osm_tag: str, lat: float, lon: float, radius: float) -> str:
    """Build the Overpass QL query string."""
    key, val = osm_tag.split("=")
    return f"""
    [out:json][timeout:30];
    (
      node["{key}"="{val}"](around:{radius},{lat},{lon});
      way["{key}"="{val}"](around:{radius},{lat},{lon});
    );
    out center tags;
    """


def _parse_elements(elements: list[dict]) -> list[dict]:
    """
    Extract useful fields from each OSM element.
    Returns a list of flat dicts (one per business).
    """
    leads = []
    for el in elements:
        tags = el.get("tags", {})

        # Get coordinates (nodes have lat/lon directly; ways have a 'center')
        if el["type"] == "node":
            lat, lon = el.get("lat"), el.get("lon")
        else:
            center = el.get("center", {})
            lat, lon = center.get("lat"), center.get("lon")

        leads.append({
            "name"        : tags.get("name", "Unknown"),
            "phone"       : tags.get("phone", tags.get("contact:phone", "")),
            "email"       : tags.get("email", tags.get("contact:email", "")),
            "website"     : tags.get("website", tags.get("contact:website", "")),
            "address"     : " ".join(filter(None, [
                                tags.get("addr:housenumber", ""),
                                tags.get("addr:street", ""),
                                tags.get("addr:city", ""),
                                tags.get("addr:postcode", ""),
                            ])).strip(),
            "opening_hours": tags.get("opening_hours", ""),
            "lat"         : lat,
            "lon"         : lon,
            "osm_id"      : el.get("id", ""),
        })
    return leads


def scrape_leads(business_type: str, location: str, max_results: int = 500) -> pd.DataFrame:
    """
    Main entry point. Returns a cleaned DataFrame of business leads.

    Parameters
    ----------
    business_type : str  e.g. "estate agents", "dentists"
    location      : str  e.g. "Bristol, UK"
    max_results   : int  cap on number of results returned

    Returns
    -------
    pd.DataFrame with columns: name, phone, email, website, address, opening_hours, lat, lon
    """
    log.info(f"Scraping: {business_type} in {location} (max {max_results})")

    # Step 1: Find OSM tag for this business type
    osm_tag = AMENITY_MAP.get(business_type.lower())
    if not osm_tag:
        # Fall back to a generic name search
        log.warning(f"No OSM tag for '{business_type}', using name~search fallback")
        osm_tag = f"name~{business_type}"

    # Step 2: Geocode the location
    lat, lon, radius = _geocode_location(location)
    time.sleep(1)   # Be polite to the API

    # Step 3: Query Overpass
    query = _build_overpass_query(osm_tag, lat, lon, radius)
    log.info("Querying Overpass API...")

    try:
        resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=40)
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.Timeout:
        log.error("Overpass API timed out. Try a smaller radius or fewer results.")
        return pd.DataFrame()
    except Exception as e:
        log.error(f"Overpass API error: {e}")
        return pd.DataFrame()

    elements = data.get("elements", [])
    log.info(f"Found {len(elements)} raw results from OSM")

    # Step 4: Parse into flat records
    leads = _parse_elements(elements)

    # Step 5: Build DataFrame and clean up
    df = pd.DataFrame(leads)
    if df.empty:
        log.warning("No results found. Try a different business type or location.")
        return df

    # Drop duplicates by name + address
    df = df.drop_duplicates(subset=["name", "address"])

    # Drop rows with no useful name
    df = df[df["name"] != "Unknown"].copy()

    # Cap at max_results
    df = df.head(max_results).reset_index(drop=True)

    log.info(f"Returning {len(df)} clean leads")
    return df
