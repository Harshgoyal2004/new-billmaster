import os
import logging
import asyncio
import aiosmtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from jinja2 import Template

logger = logging.getLogger(__name__)

GMAIL_USER = os.environ.get("GMAIL_USER", "")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")

# ─── Email Templates ─────────────────────────────────────────────────────────
NEW_ORDER_TMPL = Template("""
<html><body style="font-family:sans-serif;max-width:600px;margin:0 auto">
<div style="background:#1e40af;padding:20px;text-align:center">
  <h1 style="color:white;margin:0">New Delivery Order</h1>
</div>
<div style="padding:24px;background:#f8fafc">
  <p style="font-size:16px">A new Delivery Order has been created.</p>
  <table style="width:100%;border-collapse:collapse;margin:16px 0">
    <tr><td style="padding:8px;background:#e2e8f0;font-weight:bold">DO Number</td>
        <td style="padding:8px">{{ do_number }}</td></tr>
    <tr><td style="padding:8px;background:#e2e8f0;font-weight:bold">Party</td>
        <td style="padding:8px">{{ bill_to_name }}</td></tr>
    <tr><td style="padding:8px;background:#e2e8f0;font-weight:bold">Date</td>
        <td style="padding:8px">{{ date }}</td></tr>
    <tr><td style="padding:8px;background:#e2e8f0;font-weight:bold">Status</td>
        <td style="padding:8px">{{ status }}</td></tr>
  </table>
  <p style="color:#64748b;font-size:13px">The Delivery Order PDF is attached to this email.</p>
</div>
</body></html>
""")

CREDIT_ALERT_TMPL = Template("""
<html><body style="font-family:sans-serif;max-width:600px;margin:0 auto">
<div style="background:#dc2626;padding:20px;text-align:center">
  <h1 style="color:white;margin:0">CREDIT ORDER ALERT</h1>
</div>
<div style="padding:24px;background:#fef2f2;border:2px solid #fca5a5">
  <p style="font-size:16px;color:#dc2626;font-weight:bold">A Credit Order has been issued!</p>
  <table style="width:100%;border-collapse:collapse;margin:16px 0">
    <tr><td style="padding:8px;background:#fee2e2;font-weight:bold">DO Number</td>
        <td style="padding:8px">{{ do_number }}</td></tr>
    <tr><td style="padding:8px;background:#fee2e2;font-weight:bold">Party</td>
        <td style="padding:8px">{{ bill_to_name }}</td></tr>
    <tr><td style="padding:8px;background:#fee2e2;font-weight:bold">Created By</td>
        <td style="padding:8px">{{ created_by }}</td></tr>
  </table>
  <p style="color:#b91c1c;font-size:13px">Immediate attention required.</p>
</div>
</body></html>
""")

CORRECTION_TMPL = Template("""
<html><body style="font-family:sans-serif;max-width:600px;margin:0 auto">
<div style="background:#d97706;padding:20px;text-align:center">
  <h1 style="color:white;margin:0">Order Correction Notice</h1>
</div>
<div style="padding:24px;background:#fffbeb">
  <p style="font-size:16px">An existing order has been modified.</p>
  <table style="width:100%;border-collapse:collapse;margin:16px 0">
    <tr><td style="padding:8px;background:#fef3c7;font-weight:bold">DO Number</td>
        <td style="padding:8px">{{ do_number }}</td></tr>
    <tr><td style="padding:8px;background:#fef3c7;font-weight:bold">Party</td>
        <td style="padding:8px">{{ bill_to_name }}</td></tr>
    <tr><td style="padding:8px;background:#fef3c7;font-weight:bold">Revision #</td>
        <td style="padding:8px">{{ revision_count }}</td></tr>
  </table>
  <p style="color:#92400e;font-size:13px">Updated Delivery Order PDF is attached.</p>
</div>
</body></html>
""")

CANCEL_TMPL = Template("""
<html><body style="font-family:sans-serif;max-width:600px;margin:0 auto">
<div style="background:#6b7280;padding:20px;text-align:center">
  <h1 style="color:white;margin:0">Order Cancellation Notice</h1>
</div>
<div style="padding:24px;background:#f1f5f9">
  <p style="font-size:16px">The following order has been cancelled.</p>
  <table style="width:100%;border-collapse:collapse;margin:16px 0">
    <tr><td style="padding:8px;background:#e2e8f0;font-weight:bold">DO Number</td>
        <td style="padding:8px">{{ do_number }}</td></tr>
    <tr><td style="padding:8px;background:#e2e8f0;font-weight:bold">Party</td>
        <td style="padding:8px">{{ bill_to_name }}</td></tr>
    <tr><td style="padding:8px;background:#e2e8f0;font-weight:bold">Cancelled By</td>
        <td style="padding:8px">{{ cancelled_by }}</td></tr>
  </table>
</div>
</body></html>
""")


async def _send_mail(to_addrs: list, subject: str, html_body: str, pdf_bytes: bytes = None, pdf_name: str = "order.pdf"):
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        logger.warning("Gmail credentials not configured, skipping email: %s", subject)
        return

    msg = MIMEMultipart("mixed")
    msg["From"] = GMAIL_USER
    msg["To"] = ", ".join(to_addrs)
    msg["Subject"] = subject

    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText(html_body, "html"))
    msg.attach(alt)

    if pdf_bytes:
        att = MIMEApplication(pdf_bytes, _subtype="pdf")
        att.add_header("Content-Disposition", "attachment", filename=pdf_name)
        msg.attach(att)

    try:
        await aiosmtplib.send(
            msg,
            hostname="smtp.gmail.com",
            port=587,
            start_tls=True,
            username=GMAIL_USER,
            password=GMAIL_APP_PASSWORD,
        )
        logger.info("Email sent: %s -> %s", subject, to_addrs)
    except Exception as e:
        logger.error("Failed to send email: %s", e)


def _get_party_name(order: dict) -> str:
    """Extract first party name from items (new per-item model) or order-level fallback."""
    items = order.get("items", [])
    for item in items:
        name = item.get("bill_to_name", "")
        if name:
            return name
    return order.get("bill_to_name", "-") or "-"


async def send_new_order_email(order: dict, recipients: list, pdf_bytes: bytes = None):
    do_num = order.get("do_number", "N/A")
    html = NEW_ORDER_TMPL.render(
        do_number=do_num,
        bill_to_name=_get_party_name(order),
        date=(order.get("finalized_at") or order.get("created_at", ""))[:10],
        status=order.get("status", "FINAL"),
    )
    await _send_mail(
        recipients, f"New Delivery Order: {do_num}", html,
        pdf_bytes, f"DO_{do_num}.pdf"
    )


async def send_credit_alert_email(order: dict, recipients: list, created_by_name: str = ""):
    do_num = order.get("do_number", "N/A")
    html = CREDIT_ALERT_TMPL.render(
        do_number=do_num,
        bill_to_name=_get_party_name(order),
        created_by=created_by_name,
    )
    await _send_mail(recipients, f"CREDIT ALERT: DO {do_num}", html)


async def send_correction_email(order: dict, recipients: list, pdf_bytes: bytes = None):
    do_num = order.get("do_number", "N/A")
    html = CORRECTION_TMPL.render(
        do_number=do_num,
        bill_to_name=_get_party_name(order),
        revision_count=order.get("revision_count", 1),
    )
    await _send_mail(
        recipients, f"Order Correction: {do_num}", html,
        pdf_bytes, f"DO_{do_num}_REV{order.get('revision_count', 1)}.pdf"
    )


async def send_cancellation_email(order: dict, recipients: list, cancelled_by: str = ""):
    do_num = order.get("do_number", "N/A")
    html = CANCEL_TMPL.render(
        do_number=do_num,
        bill_to_name=_get_party_name(order),
        cancelled_by=cancelled_by,
    )
    await _send_mail(recipients, f"Order Cancelled: {do_num}", html)
