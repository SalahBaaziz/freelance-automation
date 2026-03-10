# emailer.py
# ──────────────────────────────────────────────────────────────────────────
# Sends the Excel + PDF report to the client via email.
# Uses Gmail SMTP (free). Credentials loaded from .env file — never hardcoded.
#
# Setup:
#   1. Create a .env file in this folder with:
#        EMAIL_FROM=youremail@gmail.com
#        EMAIL_PASSWORD=your_app_password
#   2. In Gmail: Settings → Security → 2FA → App Passwords → generate one
# ──────────────────────────────────────────────────────────────────────────

import smtplib
import os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
import logging

log = logging.getLogger(__name__)


def send_report(
    to_email     : str,
    subject      : str,
    business_type: str,
    location     : str,
    stats        : dict,
    attachments  : list[str],   # list of file paths to attach
    from_email   : str = "",
    password     : str = "",
):
    """
    Sends an email with the report attachments.

    from_email and password can be passed directly or loaded from .env.
    """
    # Load credentials
    if not from_email:
        from_email = os.getenv("EMAIL_FROM", "")
    if not password:
        password = os.getenv("EMAIL_PASSWORD", "")

    if not from_email or not password:
        log.warning("Email credentials not set. Skipping email send.")
        log.warning("Create a .env file with EMAIL_FROM and EMAIL_PASSWORD.")
        return False

    # Build email body
    date_str = datetime.now().strftime("%d %B %Y")
    body = f"""
Hi,

Please find attached your lead generation report for:

  Business type : {business_type.title()}
  Location      : {location}
  Date          : {date_str}

SUMMARY
──────────────────────────────
  Total leads found  : {stats.get('total_leads', 0)}
  Contactable leads  : {stats.get('contactable', 0)}
  Have email         : {stats.get('with_email', 0)}
  Have phone         : {stats.get('with_phone', 0)}
  Average lead score : {stats.get('avg_score', 0)}/100
  Top lead           : {stats.get('top_lead', 'N/A')} (score: {stats.get('top_lead_score', 0)}/100)

Two files are attached:
  1. leads_report.xlsx — Full sortable/filterable table of all leads
  2. leads_summary.pdf — Visual summary and top 20 leads

Reply to this email if you have any questions or want any adjustments.

Best,
Salah
    """.strip()

    # Construct email
    msg = MIMEMultipart()
    msg["From"]    = from_email
    msg["To"]      = to_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    # Attach files
    for filepath in attachments:
        if not os.path.exists(filepath):
            log.warning(f"Attachment not found: {filepath}")
            continue
        with open(filepath, "rb") as f:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(f.read())
        encoders.encode_base64(part)
        part.add_header(
            "Content-Disposition",
            f"attachment; filename={os.path.basename(filepath)}"
        )
        msg.attach(part)

    # Send via Gmail SMTP
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(from_email, password)
            server.sendmail(from_email, to_email, msg.as_string())
        log.info(f"Email sent to {to_email}")
        return True
    except smtplib.SMTPAuthenticationError:
        log.error("Authentication failed. Check your Gmail App Password.")
        return False
    except Exception as e:
        log.error(f"Failed to send email: {e}")
        return False
