import os
import re
import time
from collections import defaultdict, deque
from html import escape

import requests
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__, static_folder=None)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_REQUESTS = int(os.getenv("CONTACT_RATE_LIMIT", "5"))
RATE_WINDOW_SECONDS = int(os.getenv("CONTACT_RATE_WINDOW", "600"))
requests_by_ip = defaultdict(deque)


def is_rate_limited(ip):
    now = time.monotonic()
    window = requests_by_ip[ip]
    while window and now - window[0] > RATE_WINDOW_SECONDS:
        window.popleft()
    if len(window) >= MAX_REQUESTS:
        return True
    window.append(now)
    return False


def verify_turnstile(token, ip):
    secret = os.getenv("TURNSTILE_SECRET")
    if not secret:
        return True
    if not token:
        return False
    response = requests.post(
        "https://challenges.cloudflare.com/turnstile/v0/siteverify",
        data={"secret": secret, "response": token, "remoteip": ip},
        timeout=10,
    )
    response.raise_for_status()
    return response.json().get("success") is True


@app.get("/")
def index():
    return send_from_directory(app.root_path, "index.html")


@app.get("/api/config")
def public_config():
    return jsonify({"turnstileSiteKey": os.getenv("TURNSTILE_SITE_KEY", "")})


@app.get("/<path:path>")
def static_files(path):
    if path.startswith("api/"):
        return jsonify({"error": "Not found"}), 404
    return send_from_directory(app.root_path, path)


@app.post("/api/contact")
def contact():
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
    if is_rate_limited(ip):
        return jsonify({"error": "Too many requests. Please try again later."}), 429

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request."}), 400

    if data.get("website"):
        return jsonify({"ok": True}), 200

    name = str(data.get("name", "")).strip()
    company = str(data.get("company", "")).strip()
    email = str(data.get("email", "")).strip()
    message = str(data.get("message", "")).strip()
    turnstile_token = str(data.get("turnstileToken", "")).strip()

    errors = {}
    if not 2 <= len(name) <= 100:
        errors["name"] = "Enter a name of 2–100 characters."
    if len(company) > 120:
        errors["company"] = "Company name is too long."
    if not EMAIL_RE.match(email) or len(email) > 254:
        errors["email"] = "Enter a valid email address."
    if not 10 <= len(message) <= 5000:
        errors["message"] = "Message must contain 10–5000 characters."
    if errors:
        return jsonify({"error": "Please check the highlighted fields.", "fields": errors}), 400

    try:
        if not verify_turnstile(turnstile_token, ip):
            return jsonify({"error": "Spam verification failed. Please try again."}), 400
    except requests.RequestException:
        return jsonify({"error": "Spam verification is temporarily unavailable."}), 503

    api_key = os.getenv("RESEND_API_KEY")
    if not api_key:
        app.logger.error("RESEND_API_KEY is not configured")
        return jsonify({"error": "Email service is temporarily unavailable."}), 503

    recipient = os.getenv("CONTACT_RECIPIENT", "graincore@gmail.com")
    sender = os.getenv("RESEND_FROM", "Graincore <onboarding@resend.dev>")
    subject = f"New Graincore website enquiry — {company or name}"
    text = (
        f"Name: {name}\n"
        f"Company: {company or '—'}\n"
        f"Email: {email}\n\n"
        f"Message:\n{message}"
    )
    html = (
        "<h2>New Graincore website enquiry</h2>"
        f"<p><strong>Name:</strong> {escape(name)}</p>"
        f"<p><strong>Company:</strong> {escape(company or '—')}</p>"
        f"<p><strong>Email:</strong> {escape(email)}</p>"
        f"<p><strong>Message:</strong><br>{escape(message).replace(chr(10), '<br>')}</p>"
    )

    try:
        response = requests.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "from": sender,
                "to": [recipient],
                "reply_to": email,
                "subject": subject,
                "text": text,
                "html": html,
            },
            timeout=15,
        )
        if response.status_code >= 400:
            app.logger.error("Resend returned %s: %s", response.status_code, response.text)
            return jsonify({"error": "The message could not be sent. Please try again later."}), 502
    except requests.RequestException as exc:
        app.logger.error("Resend request failed: %s", exc)
        return jsonify({"error": "The email service is temporarily unavailable."}), 503

    return jsonify({"ok": True}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")), debug=os.getenv("FLASK_DEBUG") == "1")
