# config.py — Edit these settings before running
# ──────────────────────────────────────────────────────────────────────────
# This is the only file you need to change for a new client/job type.

# ── Job / Search settings ─────────────────────────────────────────────────
BUSINESS_TYPE = "estate agents"       # What kind of businesses to find
LOCATION      = "Bristol, UK"         # Where to search
MAX_RESULTS   = 100                   # How many leads to collect

# ── Output settings ───────────────────────────────────────────────────────
OUTPUT_FOLDER = "deliverables"        # Where to save Excel + PDF reports
EXCEL_FILENAME = "leads_report.xlsx"
PDF_FILENAME   = "leads_summary.pdf"

# ── Email delivery (optional — leave blank to skip) ───────────────────────
# Set these in a .env file (never hardcode passwords in code)
SEND_EMAIL    = False                 # Set True to auto-email the report
EMAIL_FROM    = ""                    # your Gmail address
EMAIL_TO      = ""                    # client's email
EMAIL_SUBJECT = f"Weekly Leads Report — {BUSINESS_TYPE} in {LOCATION}"

# ── Scheduler (optional) ──────────────────────────────────────────────────
# Set SCHEDULE_ENABLED = True and pick when to run automatically
SCHEDULE_ENABLED = False
SCHEDULE_DAY     = "monday"          # Day of week
SCHEDULE_TIME    = "08:00"           # Time (24hr format)
