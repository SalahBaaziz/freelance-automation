"""
Business lead scraper using OpenStreetMap / Overpass API.
Supports any business type via free-text query → OSM tag mapping.
Falls back to name-based keyword search for types not in the tag map.
"""

import re
import time
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable

import requests
import pandas as pd

from pipeline.email_finder import find_email

logger = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_URL  = "https://overpass-api.de/api/interpreter"

HEADERS = {
    "User-Agent": "LeadScraper/2.0 (business lead generation tool)"
}

# --------------------------------------------------------------------- #
# OSM tag map – maps common business keywords to Overpass tag filters    #
# --------------------------------------------------------------------- #
TAG_MAP: dict[str, list[tuple[str, str]]] = {
    # Food & Drink
    "restaurant":    [("amenity", "restaurant")],
    "cafe":          [("amenity", "cafe")],
    "coffee shop":   [("amenity", "cafe")],
    "bar":           [("amenity", "bar")],
    "pub":           [("amenity", "pub")],
    "fast food":     [("amenity", "fast_food")],
    "takeaway":      [("amenity", "fast_food")],
    "pizza":         [("amenity", "restaurant"), ("cuisine", "pizza")],
    "kebab":         [("amenity", "fast_food"), ("cuisine", "kebab")],
    "chinese":       [("amenity", "restaurant"), ("cuisine", "chinese")],
    "indian":        [("amenity", "restaurant"), ("cuisine", "indian")],
    "sushi":         [("amenity", "restaurant"), ("cuisine", "sushi")],
    "bakery":        [("shop", "bakery")],
    "butcher":       [("shop", "butcher")],
    "fishmonger":    [("shop", "seafood")],
    "deli":          [("shop", "deli")],
    "wine shop":     [("shop", "wine")],
    "off licence":   [("shop", "alcohol")],
    # Health
    "dentist":       [("amenity", "dentist")],
    "doctor":        [("amenity", "doctors")],
    "gp":            [("amenity", "doctors")],
    "surgery":       [("amenity", "doctors")],
    "pharmacy":      [("amenity", "pharmacy")],
    "chemist":       [("amenity", "pharmacy")],
    "optician":      [("shop", "optician")],
    "optometrist":   [("shop", "optician")],
    "hospital":      [("amenity", "hospital")],
    "clinic":        [("amenity", "clinic")],
    "physio":        [("healthcare", "physiotherapist")],
    "physiotherapist": [("healthcare", "physiotherapist")],
    "chiropractor":  [("healthcare", "chiropractor")],
    "osteopath":     [("healthcare", "osteopath")],
    "acupuncture":   [("healthcare", "acupuncturist")],
    "mental health": [("healthcare", "psychotherapist")],
    "counsellor":    [("healthcare", "counsellor")],
    "vet":           [("amenity", "veterinary")],
    "veterinary":    [("amenity", "veterinary")],
    # Beauty & Hair
    "hairdresser":   [("shop", "hairdresser")],
    "hair salon":    [("shop", "hairdresser")],
    "barber":        [("shop", "barber")],
    "barbershop":    [("shop", "barber")],
    "beauty salon":  [("shop", "beauty")],
    "beautician":    [("shop", "beauty")],
    "nail salon":    [("shop", "nail_salon")],
    "nails":         [("shop", "nail_salon")],
    "tanning":       [("shop", "tanning")],
    "tattoo":        [("shop", "tattoo")],
    "piercing":      [("shop", "tattoo")],
    "spa":           [("leisure", "spa")],
    "massage":       [("shop", "massage")],
    # Fitness
    "gym":           [("leisure", "fitness_centre")],
    "fitness":       [("leisure", "fitness_centre")],
    "sports centre": [("leisure", "sports_centre")],
    "swimming pool": [("leisure", "swimming_pool")],
    "yoga":          [("sport", "yoga")],
    "pilates":       [("sport", "pilates")],
    "boxing":        [("sport", "boxing")],
    "martial arts":  [("sport", "martial_arts")],
    "crossfit":      [("sport", "crossfit")],
    # Professional Services
    "accountant":    [("office", "accountant")],
    "accountancy":   [("office", "accountant")],
    "solicitor":     [("office", "lawyer")],
    "lawyer":        [("office", "lawyer")],
    "estate agent":  [("office", "estate_agent")],
    "letting agent": [("office", "estate_agent")],
    "insurance":     [("office", "insurance")],
    "financial advisor": [("office", "financial")],
    "mortgage":      [("office", "financial")],
    "architect":     [("office", "architect")],
    "surveyor":      [("office", "surveyor")],
    "recruitment":   [("office", "employment_agency")],
    "marketing":     [("office", "company")],
    "it company":    [("office", "it")],
    "printing":      [("shop", "copyshop")],
    "print shop":    [("shop", "copyshop")],
    # Retail
    "clothes":       [("shop", "clothes")],
    "clothing":      [("shop", "clothes")],
    "shoes":         [("shop", "shoes")],
    "jewellery":     [("shop", "jewelry")],
    "electronics":   [("shop", "electronics")],
    "supermarket":   [("shop", "supermarket")],
    "convenience store": [("shop", "convenience")],
    "newsagent":     [("shop", "newsagent")],
    "bookshop":      [("shop", "books")],
    "toy shop":      [("shop", "toys")],
    "pet shop":      [("shop", "pet")],
    "sports shop":   [("shop", "sports")],
    "furniture":     [("shop", "furniture")],
    "florist":       [("shop", "florist")],
    "flower shop":   [("shop", "florist")],
    "garden centre": [("shop", "garden_centre")],
    "hardware":      [("shop", "hardware")],
    "diy":           [("shop", "hardware")],
    "charity shop":  [("shop", "charity")],
    "antiques":      [("shop", "antiques")],
    # Transport
    "taxi":          [("amenity", "taxi")],
    "cab":           [("amenity", "taxi")],
    "minicab":       [("amenity", "taxi")],
    "car dealer":    [("shop", "car")],
    "car dealership": [("shop", "car")],
    "garage":        [("shop", "car_repair")],
    "car repair":    [("shop", "car_repair")],
    "mot":           [("shop", "car_repair")],
    "car wash":      [("amenity", "car_wash")],
    "petrol station": [("amenity", "fuel")],
    "driving school": [("amenity", "driving_school")],
    # Hospitality
    "hotel":         [("tourism", "hotel")],
    "guest house":   [("tourism", "guest_house")],
    "b&b":           [("tourism", "bed_and_breakfast")],
    "bed and breakfast": [("tourism", "bed_and_breakfast")],
    "hostel":        [("tourism", "hostel")],
    "airbnb":        [("tourism", "apartment")],
    "campsite":      [("tourism", "camp_site")],
    # Home Services
    "plumber":       [("trade", "plumber")],
    "electrician":   [("trade", "electrician")],
    "builder":       [("trade", "builder")],
    "carpenter":     [("trade", "carpenter")],
    "painter":       [("trade", "painter")],
    "cleaner":       [("office", "cleaning")],
    "cleaning":      [("office", "cleaning")],
    "locksmith":     [("shop", "locksmith")],
    "removal":       [("office", "moving")],
    # Education
    "school":        [("amenity", "school")],
    "nursery":       [("amenity", "kindergarten")],
    "nurseries":     [("amenity", "kindergarten")],
    "childcare":     [("amenity", "childcare")],
    "tutor":         [("amenity", "tutoring")],
    "language school": [("amenity", "language_school")],
    "music school":  [("amenity", "music_school")],
    "driving instructor": [("amenity", "driving_school")],
    # Leisure & Culture
    "museum":        [("tourism", "museum")],
    "gallery":       [("tourism", "gallery")],
    "theatre":       [("amenity", "theatre")],
    "cinema":        [("amenity", "cinema")],
    "library":       [("amenity", "library")],
    "nightclub":     [("amenity", "nightclub")],
    "bowling":       [("leisure", "bowling_alley")],
    "golf":          [("leisure", "golf_course")],
    "laser tag":     [("leisure", "amusement_arcade")],
    "escape room":   [("tourism", "attraction")],
    # Other
    "post office":   [("amenity", "post_office")],
    "bank":          [("amenity", "bank")],
    "atm":           [("amenity", "atm")],
    "laundry":       [("shop", "laundry")],
    "dry cleaner":   [("shop", "dry_cleaning")],
    "funeral":       [("shop", "funeral_directors")],
    "solicitors":    [("office", "lawyer")],
    "storage":       [("shop", "storage_rental")],
}


def _resolve_tags(query: str) -> list[tuple[str, str]] | None:
    """Map a free-text query to OSM tags. Returns None if no match."""
    q = query.lower().strip()
    # Exact match
    if q in TAG_MAP:
        return TAG_MAP[q]
    # Partial / substring match
    for key, tags in TAG_MAP.items():
        if key in q or q in key:
            return tags
    return None


# --------------------------------------------------------------------- #
# Geocoding                                                               #
# --------------------------------------------------------------------- #

def geocode(location: str) -> dict | None:
    """Return Nominatim result for the given location string."""
    try:
        resp = requests.get(
            NOMINATIM_URL,
            params={"q": location, "format": "json", "limit": 1, "addressdetails": 1},
            headers=HEADERS,
            timeout=10,
        )
        results = resp.json()
        if results:
            return results[0]
    except Exception as e:
        logger.warning(f"Geocode failed for '{location}': {e}")
    return None


def _bbox_from_geo(geo: dict, padding: float = 0.02) -> tuple[float, float, float, float]:
    """Return (S, W, N, E) bbox. Caps size so huge city queries don't time out."""
    MAX_SPAN = 0.8  # ~80 km — enough for any city, avoids whole-country queries
    bb = geo.get("boundingbox")
    if bb:
        s, n, w, e = float(bb[0]), float(bb[1]), float(bb[2]), float(bb[3])
    else:
        lat, lon = float(geo["lat"]), float(geo["lon"])
        s, n, w, e = lat - 0.15, lat + 0.15, lon - 0.15, lon + 0.15

    # Apply padding
    s -= padding; w -= padding; n += padding; e += padding

    # Cap span to avoid monster queries
    lat_c = (s + n) / 2
    lon_c = (w + e) / 2
    lat_span = min(n - s, MAX_SPAN)
    lon_span = min(e - w, MAX_SPAN)
    return lat_c - lat_span/2, lon_c - lon_span/2, lat_c + lat_span/2, lon_c + lon_span/2


# --------------------------------------------------------------------- #
# Overpass queries                                                        #
# --------------------------------------------------------------------- #

def _overpass_query(bbox: tuple, tag_key: str, tag_value: str, limit: int = 1000, timeout: int = 45) -> list[dict]:
    s, w, n, e = bbox
    bbox_str = f"{s},{w},{n},{e}"
    query = f"""
[out:json][timeout:{timeout}][maxsize:33554432];
(
  node["{tag_key}"="{tag_value}"]({bbox_str});
  way["{tag_key}"="{tag_value}"]({bbox_str});
);
out center tags {limit};
"""
    try:
        resp = requests.post(OVERPASS_URL, data={"data": query}, headers=HEADERS, timeout=timeout + 10)
        resp.raise_for_status()
        return resp.json().get("elements", [])
    except Exception as e:
        logger.warning(f"Overpass query failed ({tag_key}={tag_value}): {e}")
        return []


def _overpass_keyword(bbox: tuple, keyword: str, limit: int = 500, timeout: int = 45) -> list[dict]:
    """Fallback: search by name containing keyword."""
    s, w, n, e = bbox
    bbox_str = f"{s},{w},{n},{e}"
    escaped = keyword.replace('"', '\\"')
    query = f"""
[out:json][timeout:{timeout}][maxsize:16777216];
(
  node["name"~"{escaped}",i]({bbox_str});
  way["name"~"{escaped}",i]({bbox_str});
);
out center tags {limit};
"""
    try:
        resp = requests.post(OVERPASS_URL, data={"data": query}, headers=HEADERS, timeout=timeout + 10)
        resp.raise_for_status()
        return resp.json().get("elements", [])
    except Exception as e:
        logger.warning(f"Overpass keyword query failed '{keyword}': {e}")
        return []


def _element_to_row(el: dict) -> dict:
    tags = el.get("tags", {})
    center = el.get("center", {})
    lat = center.get("lat") or el.get("lat") or ""
    lon = center.get("lon") or el.get("lon") or ""

    phone = (
        tags.get("phone") or tags.get("contact:phone") or
        tags.get("contact:mobile") or ""
    )
    phone = re.sub(r"[^\d+\s\-()]", "", phone).strip()

    website = (
        tags.get("website") or tags.get("contact:website") or
        tags.get("url") or ""
    )
    if website and not website.startswith(("http://", "https://")):
        website = "https://" + website

    return {
        "name":          tags.get("name") or tags.get("operator") or "",
        "phone":         phone,
        "email":         tags.get("email") or tags.get("contact:email") or "",
        "website":       website,
        "address":       _build_address(tags),
        "postcode":      tags.get("addr:postcode") or "",
        "lat":           lat,
        "lon":           lon,
        "opening_hours": tags.get("opening_hours") or "",
        "osm_id":        f"{el.get('type','')}/{el.get('id','')}",
    }


def _build_address(tags: dict) -> str:
    parts = [
        tags.get("addr:housenumber", ""),
        tags.get("addr:street", ""),
        tags.get("addr:city", "") or tags.get("addr:town", "") or tags.get("addr:village", ""),
        tags.get("addr:postcode", ""),
    ]
    return ", ".join(p for p in parts if p)


# --------------------------------------------------------------------- #
# Email enrichment (concurrent)                                           #
# --------------------------------------------------------------------- #

def _enrich_emails(df: pd.DataFrame, log: Callable, max_workers: int = 20) -> pd.DataFrame:
    """Scrape emails from websites concurrently. Updates df['email'] in place."""
    # Only process rows that have a website but no email
    needs_email = df[(df["website"] != "") & (df["email"] == "")].index.tolist()

    if not needs_email:
        return df

    total = len(needs_email)
    counter = [0]  # mutable container to avoid nonlocal

    def _scrape(idx):
        url = df.at[idx, "website"]
        return idx, find_email(url)

    log(f"Scraping websites for emails ({total} businesses with sites)...")

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futures = {ex.submit(_scrape, idx): idx for idx in needs_email}
        for future in as_completed(futures):
            idx, email = future.result()
            if email:
                df.at[idx, "email"] = email
            counter[0] += 1
            done = counter[0]
            if done % 10 == 0 or done == total:
                found_so_far = (df.loc[needs_email, "email"] != "").sum()
                log(f"Email scan: {done}/{total} sites checked — {found_so_far} emails found")

    return df


# --------------------------------------------------------------------- #
# Main entry point                                                        #
# --------------------------------------------------------------------- #

def scrape(
    query: str,
    location: str,
    max_results: int = 500,
    log: Callable = print,
) -> pd.DataFrame:
    """
    Find businesses matching `query` in `location`.
    Returns a DataFrame with name, phone, email, website, address, etc.
    """

    # 1. Geocode
    log(f"Locating '{location}'...")
    geo = geocode(location)
    if not geo:
        log(f"ERROR: Could not find location '{location}'. Try a different spelling.")
        return pd.DataFrame()

    display_name = geo.get("display_name", location).split(",")[0]
    log(f"Found: {display_name}")

    bbox = _bbox_from_geo(geo)
    log(f"Search area: {bbox[0]:.3f}°S {bbox[1]:.3f}°W → {bbox[2]:.3f}°N {bbox[3]:.3f}°E")

    # 2. Resolve query to OSM tags
    tags = _resolve_tags(query)
    elements: list[dict] = []
    fetch_limit = max_results * 3  # fetch more than needed to survive dedup

    if tags:
        log(f"Searching OSM for '{query}' ({len(tags)} tag filter(s))...")
        for tag_key, tag_value in tags:
            batch = _overpass_query(bbox, tag_key, tag_value, limit=fetch_limit)
            elements.extend(batch)
            log(f"  [{tag_key}={tag_value}] → {len(batch)} results")
    else:
        log(f"No exact tag for '{query}', using keyword search...")
        elements = _overpass_keyword(bbox, query, limit=fetch_limit)
        log(f"  Keyword search → {len(elements)} results")

    if not elements:
        log("No businesses found in OSM for this query/location. Try different terms.")
        return pd.DataFrame()

    # 3. Convert elements → DataFrame
    rows = [_element_to_row(el) for el in elements]
    df = pd.DataFrame(rows)

    # 4. Deduplicate
    before = len(df)
    df = df.drop_duplicates(subset=["osm_id"])
    df = df[df["name"] != ""].drop_duplicates(subset=["name", "address"])
    log(f"Deduplicated: {before} → {len(df)} businesses")

    # 5. Trim to max_results before heavy web scraping
    df = df.head(max_results).copy().reset_index(drop=True)
    log(f"Processing top {len(df)} results...")

    # 6. Enrich emails from websites
    df = _enrich_emails(df, log)

    total_emails = (df["email"] != "").sum()
    total_phones = (df["phone"] != "").sum()
    total_websites = (df["website"] != "").sum()
    log(f"Done — {len(df)} businesses | {total_emails} emails | {total_phones} phones | {total_websites} websites")

    return df
