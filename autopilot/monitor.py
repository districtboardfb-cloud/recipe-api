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
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=TIMEOUT) as response:
            data = json.loads(response.read(65536).decode("utf-8", "replace") or "{}")
            if max_age_seconds is not None:
                checked_at = data.get("checked_at")
                if not checked_at:
                    return False, "Health response is missing checked_at heartbeat."
                checked_time = datetime.fromisoformat(checked_at.replace("Z", "+00:00"))
                age = (datetime.now(timezone.utc) - checked_time).total_seconds()
                if age > max_age_seconds:
                    return False, f"Messenger heartbeat is stale ({int(age)} seconds old)."
            return 200 <= response.status < 300, str(data.get("status", "reachable"))
    except urllib.error.HTTPError as exc:
        detail = exc.read(4096).decode("utf-8", "replace")
        return False, f"HTTP {exc.code}: {detail[:300]}"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {str(exc)[:200]}"


def fetch_stats():
    base = os.environ["RECIPE_API_URL"].rstrip("/")
    token = os.environ["AUTOPILOT_MONITOR_TOKEN"]
    headers = {
        "User-Agent": "Recipe-API-Autopilot/1.0",
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
    }
    request = urllib.request.Request(base + "/autopilot-stats", headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.loads(response.read(65536).decode("utf-8", "replace") or "{}")


def check_services():
    base = os.environ["RECIPE_API_URL"].rstrip("/")
    token = os.environ["AUTOPILOT_MONITOR_TOKEN"]
    return {
        name: dict(zip(("ok", "detail"), request_json(
            base + path,
            token if name == "Messenger" else None,
            90 if name == "Messenger" else None
        )))
        for name, path in ENDPOINTS.items()
    }


def format_report(results, stats):
    lines = [
        f"Checked at: {utc_now()}",
        "",
        "**SERVICE STATUS**",
    ]
    for name, item in results.items():
        lines.append(f"- {name}: {'🟢 ONLINE' if item['ok'] else '🔴 DOWN'} ({item['detail']})")

    lines.extend(["", "**DATABASE STATISTICS**"])
    if stats is None:
        lines.append("- Statistics unavailable. Check the protected /autopilot-stats endpoint.")
    else:
        lines.extend([
            f"- Total users: {stats.get('users', 'N/A'):,}" if isinstance(stats.get("users"), int) else f"- Total users: {stats.get('users', 'N/A')}",
            f"- Total recipe requests: {stats.get('requests', 'N/A'):,}" if isinstance(stats.get("requests"), int) else f"- Total recipe requests: {stats.get('requests', 'N/A')}",
            f"- Completed recipes: {stats.get('completed', 'N/A'):,}" if isinstance(stats.get("completed"), int) else f"- Completed recipes: {stats.get('completed', 'N/A')}",
            f"- Failed requests: {stats.get('failed', 'N/A'):,}" if isinstance(stats.get("failed"), int) else f"- Failed requests: {stats.get('failed', 'N/A')}",
            f"- Active reminders: {stats.get('active_reminders', 'N/A'):,}" if isinstance(stats.get("active_reminders"), int) else f"- Active reminders: {stats.get('active_reminders', 'N/A')}",
            f"- Requests today: {stats.get('requests_today') if stats.get('requests_today') is not None else 'Not available (no recognized timestamp column)'}",
        ])
    return "\n".join(lines)


def send_discord(message):
    webhook = os.environ["DISCORD_WEBHOOK_URL"].strip()
    payload = {
        "content": f"@everyone\n{message}"[:1900],
        "allowed_mentions": {"parse": ["everyone"]},
    }
    req = urllib.request.Request(
        webhook,
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Recipe-API-Autopilot/1.0",
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
            if response.status not in (200, 204):
                raise RuntimeError(f"Discord returned HTTP {response.status}")
    except urllib.error.HTTPError as exc:
        detail = exc.read(4096).decode("utf-8", "replace")
        raise RuntimeError(f"Discord HTTP {exc.code}: {detail[:500]}") from exc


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
    try:
        stats = fetch_stats()
    except Exception as exc:
        stats = None
        print(f"Statistics unavailable: {type(exc).__name__}: {exc}")

    report = format_report(results, stats)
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
