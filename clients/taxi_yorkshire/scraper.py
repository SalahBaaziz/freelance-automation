# scraper.py  — bounding-box multi-strategy scraper (OpenStreetMap / Overpass API)
import requests
import pandas as pd
import time
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s")
log = logging.getLogger(__name__)

OVERPASS_URL = "https://overpass-api.de/api/interpreter"

BBOX = (53.27878924018441, -2.1121215820312504, 54.03724084883012, -0.7882690429687501)   # (south, west, north, east)

NAME_KEYWORDS = ['taxi', 'chauffeur', 'cab', 'taxis', 'cabs', 'private transport']

TAG_QUERIES = [('amenity', 'taxi')]

RELEVANCE_WORDS = ['taxi', 'chauffeur', 'cab', 'taxis', 'cabs', 'private transport']


def _bbox_str(bbox):
    s, w, n, e = bbox
    return f"{s},{w},{n},{e}"


def _query_by_tag(key: str, val: str, bbox: tuple) -> list:
    bb = _bbox_str(bbox)
    query = f'''
    [out:json][timeout:60];
    (
      node["{key}"="{val}"]({bb});
      way["{key}"="{val}"]({bb});
    );
    out center tags;
    '''
    try:
        resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=70)
        resp.raise_for_status()
        elements = resp.json().get("elements", [])
        log.info(f"  Tag [{key}={val}]: {len(elements)} results")
        return elements
    except Exception as ex:
        log.warning(f"  Tag [{key}={val}] failed: {ex}")
        return []


def _query_by_name_keyword(keyword: str, bbox: tuple) -> list:
    bb = _bbox_str(bbox)
    query = f'''
    [out:json][timeout:60];
    (
      node["name"~"{keyword}",i]({bb});
      way["name"~"{keyword}",i]({bb});
    );
    out center tags;
    '''
    try:
        resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=70)
        resp.raise_for_status()
        elements = resp.json().get("elements", [])
        log.info(f"  Keyword [{keyword}]: {len(elements)} results")
        return elements
    except Exception as ex:
        log.warning(f"  Keyword [{keyword}] failed: {ex}")
        return []


def _parse_element(el: dict) -> dict:
    tags = el.get("tags", {})
    if el["type"] == "node":
        lat, lon = el.get("lat"), el.get("lon")
    else:
        center = el.get("center", {})
        lat, lon = center.get("lat"), center.get("lon")
    return {
        "name"         : tags.get("name", ""),
        "phone"        : tags.get("phone", tags.get("contact:phone", tags.get("mobile", ""))),
        "email"        : tags.get("email", tags.get("contact:email", "")),
        "website"      : tags.get("website", tags.get("contact:website", "")),
        "address"      : " ".join(filter(None, [
                             tags.get("addr:housenumber", ""),
                             tags.get("addr:street", ""),
                             tags.get("addr:city", ""),
                             tags.get("addr:postcode", ""),
                         ])).strip(),
        "opening_hours": tags.get("opening_hours", ""),
        "osm_type"     : tags.get("amenity", tags.get("healthcare", "")),
        "lat"          : lat,
        "lon"          : lon,
        "osm_id"       : el.get("id", ""),
    }


def _is_relevant(record: dict) -> bool:
    if not RELEVANCE_WORDS:
        return True
    name = record.get("name", "").lower()
    osm_type = record.get("osm_type", "").lower()
    return any(w.lower() in name or w.lower() in osm_type for w in RELEVANCE_WORDS)


def scrape_leads(business_type: str, location: str, max_results: int = 500) -> pd.DataFrame:
    log.info(f"Bounding-box scrape — {business_type} | bbox {BBOX} | target {max_results}")

    all_elements = []

    log.info("Strategy 1: Tag queries")
    for key, val in TAG_QUERIES:
        all_elements.extend(_query_by_tag(key, val, BBOX))
        time.sleep(2)

    log.info("Strategy 2: Name keyword searches")
    for kw in NAME_KEYWORDS:
        all_elements.extend(_query_by_name_keyword(kw, BBOX))
        time.sleep(1.5)

    log.info(f"Total raw elements: {len(all_elements)}")
    if not all_elements:
        return pd.DataFrame()

    records = [_parse_element(el) for el in all_elements]
    df = pd.DataFrame(records)

    df = df[df["name"].str.strip().str.len() > 0].copy()
    df = df.drop_duplicates(subset=["osm_id"])
    df = df.drop_duplicates(subset=["name", "address"])
    df = df[df.apply(_is_relevant, axis=1)].copy()
    df = df.head(max_results).reset_index(drop=True)

    log.info(f"Final clean leads: {len(df)}")
    return df
