# Freelance Lead-Gen Pipeline

A reusable Python automation system that scrapes business leads from OpenStreetMap, scores them, and generates professional Excel + PDF reports — ready to deliver to clients.

Built as a freelance service: input a business type and location, get a formatted leads report back in minutes.

---

## What it does

1. **Scrapes** business data from OpenStreetMap (free, no API key needed)
2. **Scores** each lead 0–100 based on data completeness (phone, email, website, address)
3. **Generates** a formatted Excel workbook and a PDF summary report
4. **Emails** the reports to the client (optional, via Gmail)

---

## Quick start

### Web UI (recommended)

```bash
pip install flask
cd web
python app.py
# open http://localhost:8080
```

A step-by-step browser interface — pick a sector, choose a business type, enter a location, and watch the pipeline run live.

### CLI

```bash
python run_pipeline.py
```

You'll be prompted to choose a sector and business type from a menu — no typing required.

---

## How it works

```
run_pipeline.py         ← CLI launcher
web/
  ├── app.py            ← Flask web UI (start here)
  └── templates/
        └── index.html  ← step wizard frontend
clients/
  └── your_project/
        ├── config.py       ← settings (auto-generated)
        ├── scraper.py      ← fetches data from OpenStreetMap
        ├── processor.py    ← cleans and scores leads
        ├── reporter.py     ← creates Excel + PDF
        ├── emailer.py      ← sends reports via Gmail
        ├── main.py         ← runs the full pipeline
        └── deliverables/
              ├── leads.xlsx
              └── summary.pdf
```

### Scraper modes

| Mode | When to use |
|------|-------------|
| **Standard** | Small areas — searches within a 10 km radius of the location centre |
| **Bounding box** | Large regions (e.g. all of Yorkshire) — uses custom coordinates + keyword searches for full coverage |

---

## Inputs

| Input | Example |
|-------|---------|
| Sector | Food & Drink, Health, Retail, etc. |
| Business type | `dentist`, `restaurant`, `estate agent` |
| Location | `Yorkshire, UK`, `Bristol, UK` |
| Max results | `500` |
| Scraper strategy | Standard radius or Bounding box |
| Email settings | optional |

Business types are chosen from a menu — no free-text entry needed.

For **bounding box mode**, you'll also be asked for:
- Coordinates (south, west, north, east) — use [bboxfinder.com](http://bboxfinder.com)
- Name keywords to search (e.g. `dentist, dental, orthodontic`)
- OSM tag queries (e.g. `amenity=dentist, healthcare=dentist`)
- Relevance filter words (to remove false positives)

---

## Outputs

### Excel (`leads.xlsx`)
- **Sheet 1 — Leads:** full table with all contacts, colour-coded by lead score
  - Green = score 80–100 (phone + email + website)
  - Yellow = score 50–79 (phone or email)
  - Red = score 0–49 (limited contact info)
  - Frozen header, auto-filter, clickable website links
- **Sheet 2 — Summary:** stats dashboard + lead score distribution chart

### PDF (`summary.pdf`)
- Summary stats table (total leads, contactable, avg score, etc.)
- Top 20 leads table, colour-coded by score
- Professional layout, ready to send to a client

---

## Lead scoring

| Field | Points |
|-------|--------|
| Phone | +35 |
| Email | +35 |
| Website | +20 |
| Address | +10 |
| **Max** | **100** |

---

## Email delivery (optional)

Reports can be automatically emailed after the pipeline runs.

**Setup:**
1. Enable 2FA on your Gmail account
2. Go to **Settings → Security → App Passwords** and generate one
3. Create a `.env` file inside your project folder:

```
EMAIL_FROM=you@gmail.com
EMAIL_PASSWORD=your_app_password
```

---

## Requirements

**Pipeline:**
```
requests, pandas, openpyxl, reportlab, python-dotenv
```
Installed automatically per-project, or manually:
```bash
pip install -r clients/your_project/requirements.txt
```

**Web UI:**
```bash
pip install flask
```

---

## Running manually

If you've already set up a project folder:

```bash
cd clients/your_project
pip install -r requirements.txt
python main.py
```

---

## Example projects

| Folder | Business type | Location | Strategy |
|--------|--------------|----------|----------|
| `clients/dentist_yorkshire` | Dentist | Yorkshire, UK | Bounding box + keywords |
| `clients/minibus_yorkshire` | Minibus & private hire | Yorkshire, UK | Bounding box + keywords |
| `clients/restaurant_bristol` | Restaurants | Bristol, UK | Standard radius |

---

## Data source

All data is sourced from [OpenStreetMap](https://www.openstreetmap.org) via the [Overpass API](https://overpass-api.de).
Data is licensed under [ODbL](https://opendatacommons.org/licenses/odbl/).
