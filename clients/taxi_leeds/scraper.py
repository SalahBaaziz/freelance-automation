# scraper.py  — standard radius-based scraper (OpenStreetMap / Overpass API)
import requests
import pandas as pd
import time
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s")
log = logging.getLogger(__name__)

AMENITY_MAP = {
    "estate agents"   : "shop=estate_agent",
    "restaurants"     : "amenity=restaurant",
    "cafes"           : "amenity=cafe",
    "dentist"         : "amenity=dentist",
    "dentists"        : "amenity=dentist",
    "gyms"            : "leisure=fitness_centre",
    "accountants"     : "office=accountant",
    "solicitors"      : "office=lawyer",
    "hairdressers"    : "shop=hairdresser",
    "pharmacies"      : "amenity=pharmacy",
    "hotels"          : "tourism=hotel",
    "taxi"            : "amenity=taxi",
    "taxis"           : "amenity=taxi",
}

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def _geocode_location(location: str) -> tuple:
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": location, "format": "json", "limit": 1}
    headers = {"User-Agent": "FreelanceLeadScraper/1.0"}
    resp = requests.get(url, params=params, headers=headers, timeout=10)
    resp.raise_for_status()
    results = resp.json()
    if not results:
        raise ValueError(f"Could not geocode: '{location}'")
    lat = float(results[0]["lat"])
    lon = float(results[0]["lon"])
    log.info(f"Geocoded '{location}' → ({lat:.4f}, {lon:.4f})")
    return lat, lon, 10_000


def _build_overpass_query(osm_tag: str, lat: float, lon: float, radius: float) -> str:
    if "=" not in osm_tag:
        raise ValueError(f"Unknown OSM tag format: '{osm_tag}'. Add it to AMENITY_MAP.")
    key, val = osm_tag.split("=")
    return f"""
    [out:json][timeout:40];
    (
      node["{key}"="{val}"](around:{radius},{lat},{lon});
      way["{key}"="{val}"](around:{radius},{lat},{lon});
    );
    out center tags;
    """


def _parse_elements(elements: list) -> list:
    leads = []
    for el in elements:
        tags = el.get("tags", {})
        if el["type"] == "node":
            lat, lon = el.get("lat"), el.get("lon")
        else:
            center = el.get("center", {})
            lat, lon = center.get("lat"), center.get("lon")
        leads.append({
            "name"         : tags.get("name", "Unknown"),
            "phone"        : tags.get("phone", tags.get("contact:phone", "")),
            "email"        : tags.get("email", tags.get("contact:email", "")),
            "website"      : tags.get("website", tags.get("contact:website", "")),
            "address"      : " ".join(filter(None, [
                                 tags.get("addr:housenumber", ""),
                                 tags.get("addr:street", ""),
                                 tags.get("addr:city", ""),
                                 tags.get("addr:postcode", ""),
                             ])).strip(),
            "opening_hours": tags.get("opening_hours", ""),
            "lat"          : lat,
            "lon"          : lon,
            "osm_id"       : el.get("id", ""),
        })
    return leads


def scrape_leads(business_type: str, location: str, max_results: int = 100) -> pd.DataFrame:
    log.info(f"Scraping: {business_type} in {location} (max {max_results})")
    osm_tag = AMENITY_MAP.get(business_type.lower())
    if not osm_tag:
        log.warning(f"No OSM tag for '{business_type}', using name fallback")
        osm_tag = f"name~{business_type}"

    lat, lon, radius = _geocode_location(location)
    time.sleep(1)

    query = _build_overpass_query(osm_tag, lat, lon, radius)
    log.info("Querying Overpass API...")
    try:
        resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=50)
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.Timeout:
        log.error("Overpass API timed out.")
        return pd.DataFrame()
    except Exception as e:
        log.error(f"Overpass API error: {e}")
        return pd.DataFrame()

    elements = data.get("elements", [])
    log.info(f"Found {len(elements)} raw results")

    leads = _parse_elements(elements)
    df = pd.DataFrame(leads)
    if df.empty:
        log.warning("No results found.")
        return df

    df = df.drop_duplicates(subset=["name", "address"])
    df = df[df["name"] != "Unknown"].copy()
    df = df.head(max_results).reset_index(drop=True)
    log.info(f"Returning {len(df)} clean leads")
    return df
