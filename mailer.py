import json
import smtplib
import threading
import urllib.error
import urllib.request
from email.message import EmailMessage
from email.utils import formataddr
from html import escape

from flask import current_app

BRAND = "God's Plan Waylife Luxury"
BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


def money(amount):
    return f"₦{amount:,}"


def sender_address():
    """The From address. With Brevo this must be a sender you verified in Brevo."""
    cfg = current_app.config
    return cfg.get('MAIL_SENDER') or cfg.get('MAIL_DEFAULT_SENDER') or cfg.get('MAIL_USERNAME')


def mail_configured():
    cfg = current_app.config
    if cfg.get('BREVO_API_KEY'):
        return bool(sender_address())
    return bool(cfg.get('MAIL_USERNAME') and cfg.get('MAIL_PASSWORD'))


def deliver_api(settings, to, subject, text, html):
    """Brevo HTTP API. Uses port 443, so it works on Render's free plan (which blocks SMTP)."""
    payload = {
        "sender": {"name": BRAND, "email": settings['sender']},
        "to": [{"email": to}],
        "subject": subject,
        "textContent": text,
    }
    if html:
        payload["htmlContent"] = html
    request = urllib.request.Request(
        BREVO_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"api-key": settings['api_key'], "content-type": "application/json", "accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20):
            return True
    except urllib.error.HTTPError as error:
        print(f"[mail] Brevo refused: {error.code} {error.read().decode('utf-8', 'ignore')}")
    except Exception as error:
        print(f"[mail] could not send: {error}")
    return False


def deliver_smtp(settings, message):
    try:
        port = int(settings['MAIL_PORT'] or 587)
        if port == 465:
            server = smtplib.SMTP_SSL(settings['MAIL_SERVER'], port, timeout=20)
        else:
            server = smtplib.SMTP(settings['MAIL_SERVER'], port, timeout=20)
            server.starttls()
        with server:
            server.login(settings['MAIL_USERNAME'], settings['MAIL_PASSWORD'])
            server.send_message(message)
        return True
    except Exception as error:
        print(f"[mail] could not send: {error}")
        return False


def send_email(to, subject, text, html=None, wait=True):
    cfg = current_app.config

    if not mail_configured():
        print(f"\n[mail not configured] To: {to}\nSubject: {subject}\n{text}\n")
        return False

    sender = sender_address()

    if cfg.get('BREVO_API_KEY'):
        job = (deliver_api, ({'api_key': cfg['BREVO_API_KEY'], 'sender': sender}, to, subject, text, html))
    else:
        settings = {key: cfg.get(key) for key in ('MAIL_SERVER', 'MAIL_PORT', 'MAIL_USERNAME', 'MAIL_PASSWORD')}
        message = EmailMessage()
        message['Subject'] = subject
        message['From'] = formataddr((BRAND, sender))
        message['To'] = to
        message.set_content(text)
        if html:
            message.add_alternative(html, subtype='html')
        job = (deliver_smtp, (settings, message))

    function, args = job
    if wait:
        return function(*args)

    threading.Thread(target=function, args=args, daemon=True).start()
    return True


def wrap(title, body):
    return f"""
    <div style="background:#ece7dc;padding:32px 12px;font-family:Arial,sans-serif;color:#0e0e0e">
      <div style="max-width:520px;margin:auto;background:#f6f2e9;border:2px solid #0e0e0e">
        <div style="background:#0e0e0e;color:#ece7dc;padding:20px 28px;text-align:center">
          <div style="font-size:17px;font-weight:800;letter-spacing:3px;text-transform:uppercase;line-height:1.35">{escape(BRAND)}</div>
          <div style="margin-top:6px;height:3px;width:46px;background:#ff4b1f;display:inline-block"></div>
        </div>
        <div style="padding:30px 28px">
          <h2 style="margin:0 0 16px;font-size:22px">{title}</h2>
          {body}
        </div>
        <div style="padding:16px 28px;border-top:1px solid #d8d2c4;font-size:12px;color:#6d675c">{escape(BRAND)}. Your style. Your statement.</div>
      </div>
    </div>
    """


def order_rows(lines):
    return "".join(
        f"<tr><td style=\"padding:8px 0;border-bottom:1px solid #d8d2c4\">{qty} x {escape(product)}</td>"
        f"<td style=\"padding:8px 0;border-bottom:1px solid #d8d2c4;text-align:right\">{money(subtotal)}</td></tr>"
        for product, qty, subtotal in lines
    )


def admin_address():
    """Store notifications go to MAIL_ADMIN if set, otherwise to the shop's own Gmail."""
    return current_app.config.get('MAIL_ADMIN') or sender_address()


# ---------------------------------------------------------------- customer emails

def send_code(to, code, purpose):
    if purpose == 'reset':
        subject = f"Your {BRAND} password reset code"
        title = "Reset your password"
        intro = "Use this code to choose a new password."
    else:
        subject = f"Your {BRAND} verification code"
        title = "Verify your email"
        intro = f"Use this code to finish creating your {BRAND} account."

    text = f"{intro}\n\nYour code: {code}\n\nIt expires in 10 minutes. If this was not you, ignore this email.\n\n{BRAND}"
    html = wrap(title, f"""
        <p style="margin:0 0 20px;line-height:1.5">{escape(intro)}</p>
        <div style="font-size:38px;font-weight:800;letter-spacing:10px;background:#0e0e0e;color:#ff4b1f;padding:18px;text-align:center">{escape(code)}</div>
        <p style="margin:20px 0 0;font-size:13px;color:#6d675c">This code expires in 10 minutes. If this was not you, you can ignore this email.</p>
    """)
    return send_email(to, subject, text, html, wait=True)


def send_welcome(to, name):
    text = f"Welcome to {BRAND}, {name}!\n\nYour account is ready. Explore the drip and watch for our unreleased pieces."
    html = wrap(f"Welcome, {escape(name)}.", f"""
        <p style="line-height:1.6">Your account is verified and ready. Explore the shop for watches, shades and caps, and keep an eye on the unreleased section for our own {escape(BRAND)} pieces.</p>
    """)
    return send_email(to, f"Welcome to {BRAND}", text, html, wait=False)


def send_password_changed(to, name):
    text = f"Hi {name}, your {BRAND} password was just changed. If this was not you, reset it again right away."
    html = wrap("Password changed", f"<p style=\"line-height:1.6\">Hi {escape(name)}, your password was just changed. If this was not you, reset it again right away.</p>")
    return send_email(to, f"Your {BRAND} password was changed", text, html, wait=False)


def send_login_alert(to, name):
    """Optional security notice after each login."""
    text = f"Hi {name}, someone just logged in to your {BRAND} account. If this was not you, reset your password right away."
    html = wrap("New login", f"<p style=\"line-height:1.6\">Hi {escape(name)}, someone just logged in to your account. If this was not you, reset your password right away.</p>")
    return send_email(to, f"New login to your {BRAND} account", text, html, wait=False)


def send_order_confirmation(to, name, order_id, lines, total, address, pay_url=None):
    rows_text = "\n".join(f"{qty} x {product} - {money(subtotal)}" for product, qty, subtotal in lines)
    text = (f"Thanks {name}! We received your order #{order_id}.\n\n{rows_text}\n\nTotal: {money(total)}\nDelivery: {address}\n\n"
            "To complete your order, message us on WhatsApp and pay as agreed. We will email you as soon as your payment is confirmed.")
    if pay_url:
        text += f"\n\nOpen WhatsApp: {pay_url}"
    button = ""
    if pay_url:
        button = (f'<p style="margin:22px 0 0"><a href="{escape(pay_url, quote=True)}" '
                  'style="display:inline-block;background:#25d366;color:#0e0e0e;font-weight:800;text-decoration:none;'
                  'padding:14px 26px;border-radius:99px;font-size:14px">Pay on WhatsApp</a></p>')
    html = wrap(f"Order #{order_id} received", f"""
        <p style="line-height:1.6">Thanks {escape(name)}, we have received your order. It is <b>waiting for payment</b>.</p>
        <table style="width:100%;border-collapse:collapse;font-size:14px">{order_rows(lines)}
          <tr><td style="padding-top:14px;font-weight:800">Total</td><td style="padding-top:14px;text-align:right;font-weight:800">{money(total)}</td></tr>
        </table>
        <p style="margin-top:20px;font-size:13px;color:#6d675c">Delivering to: {escape(address)}</p>
        <p style="line-height:1.6;margin-top:18px">To complete your order, message us on WhatsApp and pay as agreed. We will email you as soon as your payment is confirmed.</p>
        {button}
    """)
    return send_email(to, f"{BRAND} order #{order_id} received", text, html, wait=False)


def send_order_paid(to, name, order_id, total):
    text = f"Hi {name}, we have confirmed your payment of {money(total)} for order #{order_id}. We are now preparing it for delivery.\n\n{BRAND}"
    html = wrap(f"Payment confirmed", f"""
        <p style="line-height:1.6">Hi {escape(name)}, we have confirmed your payment of <b>{money(total)}</b> for order <b>#{order_id}</b>.</p>
        <p style="line-height:1.6">We are now preparing your order for delivery. We will email you again when it has been delivered.</p>
    """)
    return send_email(to, f"Payment confirmed for order #{order_id}", text, html, wait=False)


def send_order_delivered(to, name, order_id):
    text = f"Hi {name}, your order #{order_id} has been delivered. Thank you for shopping with {BRAND}!"
    html = wrap("Order delivered", f"""
        <p style="line-height:1.6">Hi {escape(name)}, your order <b>#{order_id}</b> has been delivered.</p>
        <p style="line-height:1.6">Thank you for shopping with {escape(BRAND)}. Your style. Your statement.</p>
    """)
    return send_email(to, f"Your order #{order_id} has been delivered", text, html, wait=False)


# ---------------------------------------------------------------- store (admin) emails

def send_admin_new_order(order_id, name, email, lines, total, address):
    to = admin_address()
    if not to:
        return False
    rows_text = "\n".join(f"{qty} x {product} - {money(subtotal)}" for product, qty, subtotal in lines)
    text = f"New order #{order_id} from {name} ({email}).\n\n{rows_text}\n\nTotal: {money(total)}\nDelivery: {address}"
    html = wrap(f"New order #{order_id}", f"""
        <p style="line-height:1.6"><b>{escape(name)}</b> ({escape(email)}) just placed an order.</p>
        <table style="width:100%;border-collapse:collapse;font-size:14px">{order_rows(lines)}
          <tr><td style="padding-top:14px;font-weight:800">Total</td><td style="padding-top:14px;text-align:right;font-weight:800">{money(total)}</td></tr>
        </table>
        <p style="margin-top:20px;font-size:13px;color:#6d675c">Deliver to: {escape(address)}</p>
    """)
    return send_email(to, f"New order #{order_id} - {money(total)}", text, html, wait=False)


def send_admin_new_user(name, email):
    to = admin_address()
    if not to:
        return False
    text = f"New customer joined {BRAND}: {name} ({email})."
    html = wrap("New customer", f"<p style=\"line-height:1.6\"><b>{escape(name)}</b> ({escape(email)}) just created a verified account.</p>")
    return send_email(to, f"New customer: {name}", text, html, wait=False)


def send_admin_stock_alert(product_name, qty):
    to = admin_address()
    if not to:
        return False
    state = "is OUT OF STOCK" if qty <= 0 else f"is running low ({qty} left)"
    text = f"{product_name} {state}. Restock it in the admin area."
    html = wrap("Stock alert", f"<p style=\"line-height:1.6\"><b>{escape(product_name)}</b> {escape(state)}. Restock it in the admin area.</p>")
    return send_email(to, f"Stock alert: {product_name}", text, html, wait=False)