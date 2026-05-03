# scraper.py  — standard radius-based scraper (OpenStreetMap / Overpass API)
import requests
import pandas as pd
import time
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s")
log = logging.getLogger(__name__)

AMENITY_MAP = {
    # Food & drink
    "restaurant"      : "amenity=restaurant",
    "restaurants"     : "amenity=restaurant",
    "cafe"            : "amenity=cafe",
    "cafes"           : "amenity=cafe",
    "coffee shop"     : "amenity=cafe",
    "pub"             : "amenity=pub",
    "pubs"            : "amenity=pub",
    "bar"             : "amenity=bar",
    "bars"            : "amenity=bar",
    "fast food"       : "amenity=fast_food",
    "takeaway"        : "amenity=fast_food",
    "bakery"          : "shop=bakery",
    # Health
    "dentist"         : "amenity=dentist",
    "dentists"        : "amenity=dentist",
    "doctor"          : "amenity=doctors",
    "doctors"         : "amenity=doctors",
    "gp"              : "amenity=doctors",
    "pharmacy"        : "amenity=pharmacy",
    "pharmacies"      : "amenity=pharmacy",
    "optician"        : "shop=optician",
    "opticians"       : "shop=optician",
    "physiotherapy"   : "healthcare=physiotherapist",
    "physio"          : "healthcare=physiotherapist",
    "veterinary"      : "amenity=veterinary",
    "vet"             : "amenity=veterinary",
    "vets"            : "amenity=veterinary",
    # Fitness
    "gym"             : "leisure=fitness_centre",
    "gyms"            : "leisure=fitness_centre",
    "fitness"         : "leisure=fitness_centre",
    "yoga"            : "leisure=fitness_centre",
    "sports centre"   : "leisure=sports_centre",
    # Beauty & hair
    "hairdresser"     : "shop=hairdresser",
    "hairdressers"    : "shop=hairdresser",
    "barber"          : "shop=barber",
    "barbers"         : "shop=barber",
    "beauty salon"    : "shop=beauty",
    "nail salon"      : "shop=beauty",
    # Professional services
    "accountant"      : "office=accountant",
    "accountants"     : "office=accountant",
    "solicitor"       : "office=lawyer",
    "solicitors"      : "office=lawyer",
    "lawyer"          : "office=lawyer",
    "lawyers"         : "office=lawyer",
    "estate agent"    : "shop=estate_agent",
    "estate agents"   : "shop=estate_agent",
    "insurance"       : "office=insurance",
    "financial advisor": "office=financial",
    # Retail
    "supermarket"     : "shop=supermarket",
    "convenience store": "shop=convenience",
    "clothes"         : "shop=clothes",
    "clothing"        : "shop=clothes",
    "shoes"           : "shop=shoes",
    "electronics"     : "shop=electronics",
    "furniture"       : "shop=furniture",
    "florist"         : "shop=florist",
    "florists"        : "shop=florist",
    "jewellery"       : "shop=jewellery",
    "jewelry"         : "shop=jewellery",
    "bookshop"        : "shop=books",
    "bookstore"       : "shop=books",
    # Transport
    "taxi"            : "amenity=taxi",
    "taxis"           : "amenity=taxi",
    "car wash"        : "amenity=car_wash",
    "garage"          : "shop=car_repair",
    "car repair"      : "shop=car_repair",
    "car dealer"      : "shop=car",
    "petrol station"  : "amenity=fuel",
    "fuel"            : "amenity=fuel",
    # Hospitality
    "hotel"           : "tourism=hotel",
    "hotels"          : "tourism=hotel",
    "guest house"     : "tourism=guest_house",
    "b&b"             : "tourism=guest_house",
    "hostel"          : "tourism=hostel",
    # Other
    "school"          : "amenity=school",
    "nursery"         : "amenity=kindergarten",
    "childcare"       : "amenity=kindergarten",
    "church"          : "amenity=place_of_worship",
    "mosque"          : "amenity=place_of_worship",
    "bank"            : "amenity=bank",
    "atm"             : "amenity=atm",
    "post office"     : "amenity=post_office",
    "library"         : "amenity=library",
    "cinema"          : "amenity=cinema",
    "theatre"         : "amenity=theatre",
    "museum"          : "tourism=museum",
    "laundry"         : "shop=laundry",
    "dry cleaner"     : "shop=dry_cleaning",
    "dry cleaners"    : "shop=dry_cleaning",
    "plumber"         : "shop=plumber",
    "electrician"     : "craft=electrician",
    "architect"       : "office=architect",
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


def _build_tag_query(key: str, val: str, lat: float, lon: float, radius: float) -> str:
    return f"""
    [out:json][timeout:40];
    (
      node["{key}"="{val}"](around:{radius},{lat},{lon});
      way["{key}"="{val}"](around:{radius},{lat},{lon});
    );
    out center tags;
    """


def _build_name_query(keyword: str, lat: float, lon: float, radius: float) -> str:
    return f"""
    [out:json][timeout:40];
    (
      node["name"~"{keyword}",i](around:{radius},{lat},{lon});
      way["name"~"{keyword}",i](around:{radius},{lat},{lon});
    );
    out center tags;
    """


def _run_query(query: str) -> list:
    try:
        resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=50)
        resp.raise_for_status()
        return resp.json().get("elements", [])
    except requests.exceptions.Timeout:
        log.error("Overpass API timed out.")
        return []
    except Exception as e:
        log.error(f"Overpass API error: {e}")
        return []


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
    lat, lon, radius = _geocode_location(location)
    time.sleep(1)

    osm_tag = AMENITY_MAP.get(business_type.lower())
    if osm_tag:
        key, val = osm_tag.split("=", 1)
        log.info(f"Using OSM tag: {key}={val}")
        query = _build_tag_query(key, val, lat, lon, radius)
    else:
        log.warning(f"No OSM tag for '{business_type}', falling back to name search")
        query = _build_name_query(business_type, lat, lon, radius)

    log.info("Querying Overpass API...")
    elements = _run_query(query)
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
