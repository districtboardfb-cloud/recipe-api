"""Independent Recipe-API monitor for GitHub Actions."""
from __future__ import annotations
import argparse, json, os, smtplib, ssl, sys, urllib.error, urllib.request
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

STATE_PATH = Path("autopilot-state.json")
TIMEOUT = 20
ENDPOINTS = {"API": "/health", "Database": "/db-health", "Messenger": "/messenger-health"}

def utc_now():
    return datetime.now(timezone.utc).isoformat()

def request_json(url, token=None, max_age_seconds=None):
    headers = {"User-Agent": "Recipe-API-Autopilot/1.0", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=TIMEOUT) as r:
            data = json.loads(r.read(65536).decode("utf-8", "replace") or "{}")
            if max_age_seconds is not None:
                checked_at = data.get("checked_at")
                if not checked_at:
                    return False, "Health response is missing checked_at heartbeat."
                checked_time = datetime.fromisoformat(checked_at.replace("Z", "+00:00"))
                age = (datetime.now(timezone.utc) - checked_time).total_seconds()
                if age > max_age_seconds:
                    return False, f"Messenger heartbeat is stale ({int(age)} seconds old)."
            return 200 <= r.status < 300, str(data.get("status", "reachable"))
    except urllib.error.HTTPError as exc:
        detail = exc.read(4096).decode("utf-8", "replace")
        return False, f"HTTP {exc.code}: {detail[:300]}"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {str(exc)[:200]}"

def check_services():
    base = os.environ["RECIPE_API_URL"].rstrip("/")
    token = os.environ["AUTOPILOT_MONITOR_TOKEN"]
    return {name: dict(zip(("ok", "detail"), request_json(base + path, token if name == "Messenger" else None, 90 if name == "Messenger" else None)))
            for name, path in ENDPOINTS.items()}

def send_discord(message):
    webhook = os.environ["DISCORD_WEBHOOK_URL"].strip()
    req = urllib.request.Request(webhook, data=json.dumps({"content": message[:1900]}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        if r.status not in (200, 204):
            raise RuntimeError(f"Discord returned HTTP {r.status}")

def send_email(subject, body):
    required = ("SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD", "ALERT_EMAIL_FROM", "ALERT_EMAIL_TO")
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        raise RuntimeError("Missing email configuration: " + ", ".join(missing))
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, os.environ["ALERT_EMAIL_FROM"], os.environ["ALERT_EMAIL_TO"]
    msg.set_content(body)
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587")), timeout=TIMEOUT) as smtp:
        smtp.ehlo()
        smtp.starttls(context=ssl.create_default_context())
        smtp.ehlo()
        smtp.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(msg)

def deliver(subject, body):
    errors = []
    for name, action in (("Discord", lambda: send_discord(f"**{subject}**\n{body}")),
                         ("Email", lambda: send_email(subject, body))):
        try:
            action()
            print(f"{name} notification sent.")
        except Exception as exc:
            errors.append(f"{name}: {type(exc).__name__}: {exc}")
            print(f"{name} notification failed: {type(exc).__name__}: {exc}")
    if errors:
        raise RuntimeError("Notification delivery issue: " + " | ".join(errors))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--daily", action="store_true")
    args = parser.parse_args()
    results = check_services()
    current = {name: bool(item["ok"]) for name, item in results.items()}
    report = "\n".join([f"Checked at: {utc_now()}", ""] +
        [f"- {name}: {'OK' if item['ok'] else 'DOWN'} ({item['detail']})" for name, item in results.items()])
    previous = {}
    if STATE_PATH.exists():
        try:
            previous = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    all_ok = all(current.values())
    if args.daily:
        deliver("Recipe-API daily health report", report)
    else:
        changes = []
        for name, ok in current.items():
            old = previous.get("services", {}).get(name)
            if old is None and not ok:
                changes.append(f"{name} is DOWN: {results[name]['detail']}")
            elif old is True and not ok:
                changes.append(f"{name} went DOWN: {results[name]['detail']}")
            elif old is False and ok:
                changes.append(f"{name} has RECOVERED.")
        if changes:
            deliver("Recipe-API recovery" if all_ok else "Recipe-API alert", "\n".join(changes) + "\n\n" + report)
        else:
            print("No service state changes. No alert sent.")
    STATE_PATH.write_text(json.dumps({"checked_at": utc_now(), "services": current}, indent=2), encoding="utf-8")
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
