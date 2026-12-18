"""HTML invoices and WhatsApp fee reminders."""

import html
import os
import re
import urllib.parse

import config
import core


def invoice_number(bill):
    digits = re.sub(r"\D", "", str(bill.get("created", "")))
    return f"IHF-{bill['month'].replace('-', '')}-{bill['id']:04d}" \
        if bill.get("id") else f"IHF-{digits[:8]}"


def generate_invoice_html(bill):
    """Complete printable invoice page for one bill."""
    def esc(key):
        return html.escape(str(bill.get(key, "")))

    status = core.bill_status(bill)
    stamp = {"Paid": "#1e9e63", "Pending": "#c77700", "Overdue": "#d1352b"}
    w = config.WEEKS_PER_MONTH
    discount_row = ""
    if bill["discount"]:
        discount_row = (f"<tr><td>Discount</td><td>{esc('discount_name')} on "
                        f"membership fee</td><td class='a'>- "
                        f"{core.money(bill['discount'])}</td></tr>")
    paid_line = (f"Paid via {esc('method')} on {esc('paid_date')}"
                 if bill["status"] == "Paid"
                 else f"Due by {core.due_date(bill['month']).strftime('%d %B %Y')}")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Invoice {html.escape(invoice_number(bill))}</title>
<style>
 body{{font-family:Segoe UI,Arial,sans-serif;color:#171b22;max-width:720px;margin:40px auto;padding:0 16px}}
 header{{background:#14181f;color:#fff;padding:22px 28px;border-radius:8px;border-bottom:5px solid #ff6a13}}
 header h1{{margin:0;font-size:24px;letter-spacing:1.5px}} header p{{margin:4px 0 0;color:#c4cad4}}
 .meta{{display:flex;justify-content:space-between;margin:24px 0}}
 .stamp{{display:inline-block;border:2px solid {stamp[status]};color:{stamp[status]};padding:2px 12px;border-radius:4px;font-weight:bold;letter-spacing:2px}}
 table{{width:100%;border-collapse:collapse}} th,td{{padding:10px 12px;border-bottom:1px solid #e4e7ec;text-align:left}}
 th{{background:#f1f4f8}} .a{{text-align:right}}
 .total td{{font-size:18px;font-weight:bold;border-top:2px solid #14181f;border-bottom:none}}
 .note{{color:#6b7482;font-size:13px;margin-top:22px}}
</style></head><body>
<header><h1>{html.escape(config.CLUB_NAME)}</h1><p>{html.escape(config.CLUB_CITY)} | Monthly Membership Invoice</p></header>
<div class="meta">
 <div><strong>Member</strong><br>{esc('member_name')}<br>{esc('plan')} plan | {bill['weight']:g} kg | Goal: {esc('goal')}</div>
 <div style="text-align:right"><strong>{html.escape(invoice_number(bill))}</strong><br>
 {html.escape(core.month_name(bill['month']))}<br><span class="stamp">{status.upper()}</span></div>
</div>
<table>
 <tr><th>Item</th><th>Calculation</th><th class="a">Amount</th></tr>
 <tr><td>Membership</td><td>{esc('plan')} plan, monthly</td><td class="a">{core.money(bill['membership_fee'])}</td></tr>
 <tr><td>Personal training</td><td>{bill['sessions']} sessions x {w} weeks x {core.money(config.PT_RATE_PER_SESSION)}</td><td class="a">{core.money(bill['pt_fee'])}</td></tr>
 <tr><td>Group class passes</td><td>{bill['classes']} x {core.money(config.CLASS_PASS_FEE)}</td><td class="a">{core.money(bill['class_fee'])}</td></tr>
 {discount_row}
 <tr class="total"><td colspan="2">Total</td><td class="a">{core.money(bill['total'])}</td></tr>
</table>
<p class="note">{paid_line}<br>Progress: {esc('progress_note')}<br>
Payment methods: {html.escape(', '.join(config.PAYMENT_METHODS))}<br>{html.escape(config.GYM_NOTE)}</p>
</body></html>
"""


def save_invoice(bill, folder=None):
    """Write the invoice file and return its path."""
    folder = folder or os.path.join(config.data_folder(), "invoices")
    os.makedirs(folder, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9]+", "_", bill["member_name"]).strip("_")
    path = os.path.join(folder, f"{invoice_number(bill)}_{safe}.html")
    with open(path, "w", encoding="utf-8") as file:
        file.write(generate_invoice_html(bill))
    return path


def reminder_text(bill):
    """Polite fee reminder to send on WhatsApp."""
    due = core.due_date(bill["month"]).strftime("%d %B")
    return (f"Assalam-o-Alaikum {bill['member_name']}, this is a reminder "
            f"from {config.CLUB_NAME.title()}. Your membership fee for "
            f"{core.month_name(bill['month'])} is {core.money(bill['total'])} "
            f"(due {due}). You can pay by "
            f"{', '.join(config.PAYMENT_METHODS)}. JazakAllah!")


def whatsapp_url(bill):
    """wa.me link with the reminder, or None if there is no phone number."""
    number = core.phone_international(bill.get("phone", ""))
    if not number:
        return None
    return f"https://wa.me/{number}?text={urllib.parse.quote(reminder_text(bill))}"


def export_bills_csv(path, bills):
    """Write bills to a CSV that opens in Excel. Text starting with = + - @
    gets a leading quote so spreadsheets cannot run it as a formula."""
    import csv
    columns = ["month", "member_name", "plan", "weight", "goal", "sessions",
               "classes", "discount_name", "membership_fee", "pt_fee",
               "class_fee", "discount", "total", "status", "method",
               "paid_date"]

    def safe(value):
        return "'" + value if isinstance(value, str) and value[:1] in "=+-@" \
            else value

    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        for bill in bills:
            row = dict(bill, status=core.bill_status(bill))
            writer.writerow([safe(row.get(c, "")) for c in columns])
    return len(bills)
