"""
Email extraction from business websites.
Visits website pages, extracts emails via regex + mailto links.
Prioritises domain-matching emails and filters out false positives.
"""

import re
import time
import logging
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

EMAIL_RE = re.compile(
    r'\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,7}\b'
)

OBFUSCATED_RE = re.compile(
    r'([A-Za-z0-9._%+\-]+)\s*[\[\(]at[\]\)]\s*([A-Za-z0-9.\-]+)\s*[\[\(]dot[\]\)]\s*([A-Za-z]{2,7})',
    re.IGNORECASE,
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-GB,en;q=0.9",
}

# Domains / patterns that are always noise
BLACKLIST = {
    "example.com", "test.com", "domain.com", "email.com",
    "yoursite.com", "wordpress.com", "wixpress.com", "squarespace.com",
    "shopify.com", "sentry.io", "w3.org", "schema.org", "google.com",
    "facebook.com", "twitter.com", "instagram.com", "linkedin.com",
    "apple.com", "microsoft.com", "amazon.com", "cloudflare.com",
    "github.com", "jsdelivr.net", "cdnjs.com", "gravatar.com",
    "jquery.com", "fontawesome.com", "bootstrapcdn.com",
}

BLACKLIST_PREFIXES = {
    "noreply", "no-reply", "donotreply", "do-not-reply",
    "bounce", "mailer-daemon", "postmaster", "abuse", "spam",
    "notifications", "alerts", "updates", "newsletter",
}

# Pages most likely to have contact emails
CONTACT_PATHS = [
    "/contact",
    "/contact-us",
    "/contact_us",
    "/contactus",
    "/get-in-touch",
    "/about",
    "/about-us",
    "/about_us",
    "/reach-us",
    "/reach-out",
    "/enquiry",
    "/enquiries",
    "/hello",
]


def _get_domain(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().lstrip("www.")
    except Exception:
        return ""


def _is_valid_email(email: str, domain: str = "") -> bool:
    email = email.lower()
    local, _, edomain = email.partition("@")

    # Basic length check
    if len(local) < 1 or len(edomain) < 4:
        return False

    # Blacklisted domains (also catches subdomains like sentry-next.wixpress.com)
    if edomain in BLACKLIST or any(edomain.endswith("." + b) for b in BLACKLIST):
        return False

    # Blacklisted prefixes
    if any(local.startswith(p) for p in BLACKLIST_PREFIXES):
        return False

    # File extension false positives (e.g. image.png@somewhere)
    if re.search(r'\.(png|jpg|gif|svg|ico|css|js|woff|ttf)$', local):
        return False

    # Long hex-looking locals are often tracking IDs, not real emails
    if len(local) > 32 and re.match(r'^[a-f0-9]+$', local):
        return False

    return True


def _extract_emails_from_html(html: str, domain: str) -> list[str]:
    """Pull all emails from raw HTML, including obfuscated ones."""
    found = set()

    # Standard regex
    for match in EMAIL_RE.finditer(html):
        e = match.group(0).lower()
        if _is_valid_email(e, domain):
            found.add(e)

    # Obfuscated: user [at] domain [dot] com
    for match in OBFUSCATED_RE.finditer(html):
        e = f"{match.group(1)}@{match.group(2)}.{match.group(3)}".lower()
        if _is_valid_email(e, domain):
            found.add(e)

    # mailto: links (most reliable)
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all("a", href=re.compile(r'^mailto:', re.I)):
        raw = tag["href"].replace("mailto:", "").split("?")[0].strip().lower()
        if EMAIL_RE.match(raw) and _is_valid_email(raw, domain):
            found.add(raw)

    return list(found)


def _fetch(session: requests.Session, url: str, timeout: int = 8) -> str | None:
    try:
        resp = session.get(url, timeout=timeout, allow_redirects=True)
        if resp.status_code == 200 and "text/html" in resp.headers.get("Content-Type", ""):
            return resp.text
    except Exception:
        pass
    return None


def _rank_emails(emails: list[str], domain: str) -> list[str]:
    """Sort so domain-matching business emails come first."""
    def score(e):
        local = e.split("@")[0]
        edomain = e.split("@")[1]
        pts = 0
        if domain and domain in edomain:
            pts += 100
        # Prefer generic-but-real addresses
        if local in {"info", "hello", "contact", "enquiries", "enquiry", "admin", "office"}:
            pts += 10
        return pts

    return sorted(emails, key=score, reverse=True)


def find_email(website_url: str, timeout: int = 7) -> str:
    """
    Given a business website URL, return the best contact email found.
    Returns empty string if nothing found.
    """
    if not website_url:
        return ""

    # Normalise URL
    url = website_url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    domain = _get_domain(url)
    base = url.rstrip("/")

    session = requests.Session()
    session.headers.update(HEADERS)

    all_emails: set[str] = set()

    # 1. Try homepage first
    html = _fetch(session, url, timeout)
    if html:
        all_emails.update(_extract_emails_from_html(html, domain))

    # 2. If no email yet, try contact / about pages
    if not all_emails:
        for path in CONTACT_PATHS:
            candidate = base + path
            html = _fetch(session, candidate, timeout)
            if html:
                found = _extract_emails_from_html(html, domain)
                all_emails.update(found)
                if found:
                    break  # Stop as soon as we find something

    if not all_emails:
        return ""

    ranked = _rank_emails(list(all_emails), domain)
    return ranked[0]


def guess_emails(domain: str) -> list[str]:
    """
    Generate likely email addresses for a domain we couldn't scrape.
    Useful as a last-resort fallback for businesses with websites but no visible email.
    """
    if not domain:
        return []
    d = domain.lstrip("www.")
    return [f"info@{d}", f"hello@{d}", f"contact@{d}", f"enquiries@{d}"]
