# Freelance Automation — Full Game Plan

---

## The Business Model in One Line

> Find businesses doing something manually that takes hours.
> Automate it in Python. Charge £150–700. Repeat.

---

## What You're Selling

Most clients don't know they want "Python automation". They want:
- "Stop doing this by hand every Monday morning"
- "Get this data without paying a subscription"
- "Send this report automatically"
- "Know when a competitor changes their prices"

You translate their pain into code. That's the whole business.

---

## Phase 1 — Getting Your First Client (Week 1–2)

### Step 1: Pick one niche to start
Don't try to serve everyone. Pick one of these to start:

| Niche | Common jobs | Avg price |
|-------|-------------|-----------|
| Estate agents | Lead scrapers, Rightmove monitoring, PDF reports | £200–500 |
| E-commerce sellers | Competitor price tracking, stock alerts | £150–400 |
| Recruiters | LinkedIn scrapers, CV parsers, job board monitors | £200–600 |
| Marketing agencies | Social media data, ad performance reports | £150–500 |
| Accountants / solicitors | Invoice automation, data entry elimination | £300–800 |

### Step 2: Set up your presence (1 day)
- **Upwork profile** — headline: "Python Automation & Web Scraping | Data Pipelines & Reports"
- **LinkedIn** — add "Freelance Python Developer | Automation & Scrapers" to your headline
- **Portfolio folder** — the example project in this repo IS your portfolio piece. Run it, screenshot the Excel and PDF output, upload to Upwork.

### Step 3: Send 10 proposals/messages per day
Use the templates in `outreach/email_templates.md`.
- Upwork: Apply to 5–10 jobs/day. Filter by: Python, automation, web scraping, data.
- Reddit: Search r/entrepreneur, r/smallbusiness for "automate", "scrape", "spreadsheet" — comment offering help.
- LinkedIn: DM 5 people/day who match your niche.

**Target:** First paid job within 2 weeks.

---

## Phase 2 — Running a Project (Day 1–5 of any job)

### The workflow for every project

```
Discovery call → Tech plan → Build → Review → Deliver → Upsell
```

**Day 0 (before call):**
- Use the "Research the client's industry" Claude prompt
- Prepare 5 smart questions from the "scoping" prompt

**Day 1 (after call):**
- Use the "Turn call notes into a tech plan" Claude prompt
- Send the proposal (template in `outreach/proposal_template.md`)
- Take 50% deposit before starting

**Days 2–4 (building):**
- Use the "Project kickoff context" Claude prompt at the start of every session
- Structure every project like this example: `config.py → scraper.py → processor.py → reporter.py → main.py`
- Send a working prototype by Day 2 even if rough — clients love seeing progress

**Day 5 (delivery):**
- Use the "Polish before delivery" Claude prompt
- Use the "Write the handover README" Claude prompt
- Send the delivery email (Claude prompt for this too)
- Take final 50% payment

---

## Phase 3 — Scaling (Month 2+)

### Retainers
After delivery, wait 2 weeks then send:
> "Hey [Name], hope the tool is running well. I'm putting together a small maintenance package for a few clients — monthly tweaks, updates when the site changes, new features. Would something like £100–200/mo be useful to you?"

3 retainer clients = £300–600 passive every month.

### Productise your best projects
If you build the same type of thing more than twice:
1. Generalise it (like this example project — `config.py` is the only thing that changes)
2. Sell it as a product rather than a custom build
3. Price it at £50–150 as a "template" or £300+ as a "done for you" setup

### Hire out when you're full
When you have more work than time:
- Post on Upwork looking for a junior dev
- Pay them £15–25/hr, charge the client £50–80/hr
- You become the account manager + QA

---

## Tech Stack (keep it simple)

Every project uses a variation of this stack:

| Component | Library | Why |
|-----------|---------|-----|
| Scraping | `requests` + `BeautifulSoup` | Simple, reliable |
| JS-heavy sites | `playwright` or `selenium` | When the page needs a browser |
| Data processing | `pandas` | Standard, fast |
| Excel output | `openpyxl` | Clients love Excel |
| PDF output | `reportlab` | Professional-looking PDFs |
| Email delivery | `smtplib` (built-in) | No extra cost |
| Scheduling | `schedule` | Simple cron-like runner |
| APIs | `requests` | Works for 90% of APIs |
| Config / secrets | `python-dotenv` | Never hardcode passwords |

---

## The Example Project (in `example_project/`)

This is a **business lead generator** — it:

1. Takes a business type ("estate agents") and location ("Bristol, UK")
2. Searches OpenStreetMap (free, no API key) for matching businesses
3. Extracts name, phone, email, website, address
4. Scores each lead by data completeness (0–100)
5. Generates a formatted Excel workbook (filtered, colour-coded, chart)
6. Generates a professional PDF summary report
7. Optionally emails both files automatically
8. Can run on a schedule (weekly Monday 8am, etc.)

**To run it:**
```bash
cd example_project
pip install -r requirements.txt
python main.py
# or with custom args:
python main.py --type "dentists" --location "Manchester, UK" --max 50
```

**Output files** go to `deliverables/`:
- `leads_report.xlsx`
- `leads_summary.pdf`

**To adapt for a real client job:**
- Change `config.py` (business type, location, email settings)
- Swap `scraper.py` for the client's specific data source
- Everything else (processor, reporter, emailer, main) stays the same

---

## Prompts to Use (in `claude_prompts/prompts.md`)

Every prompt you need, at every stage:

| Stage | Prompt |
|-------|--------|
| Pre-call | "Research the client's industry" |
| Post-call | "Turn call notes into a tech plan" |
| Build start | "Project kickoff context" |
| Build specific part | "Build a specific component" |
| Debugging | "Debug something" |
| Pre-delivery | "Polish before delivery" |
| Delivery | "Write the handover README" + "Write the client email" |
| Post-delivery | "Identify upsell opportunities" |

---

## Income Targets

| Month | Goal | How |
|-------|------|-----|
| Month 1 | £300–500 | 2–3 small projects |
| Month 2 | £700–1200 | 3–4 projects + first retainer |
| Month 3 | £1500–2500 | Mix of projects + 3 retainers |
| Month 6 | £3000–5000 | Systems in place, repeat clients, maybe subcontracting |

These are conservative. A single medium project a week is already £1400/mo alongside your degree.

---

## File Structure of This Repo

```
freelance-automation-starter/
│
├── PLAN.md                          ← You are here
│
├── outreach/
│   ├── email_templates.md           ← Cold outreach + Upwork proposals
│   ├── pricing_guide.md             ← How to price and scope
│   └── proposal_template.md        ← Send this after the call
│
├── claude_prompts/
│   └── prompts.md                   ← Every Claude prompt for every stage
│
├── example_project/                 ← Working Python project (your portfolio piece)
│   ├── config.py                    ← ← ← Only file to change per client
│   ├── scraper.py                   ← Data collection
│   ├── processor.py                 ← Cleaning + enrichment + scoring
│   ├── reporter.py                  ← Excel + PDF generation
│   ├── emailer.py                   ← Automated email delivery
│   ├── main.py                      ← Entry point (run this)
│   └── requirements.txt
│
└── deliverables/                    ← Output files land here (gitignored)
```
