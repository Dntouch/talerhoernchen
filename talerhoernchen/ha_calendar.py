"""Outbound-only calendar requests to a local Home Assistant automation."""

import hashlib
import http.client
import json
import re
from datetime import date, timedelta

from ledger import reminder_target

# The only secret is the generated suffix. Never accept a URL, entity or service.
WEBHOOK = re.compile(r"talerhoernchen_[0-9a-f]{48}")


class CalendarError(Exception):
    """Only these local messages may leave the server."""


def configure(data, fields):
    if fields.get("remove") is True:
        data.pop("calendarWebhook", None)
        return
    if data.get("calendarWebhook"):
        raise ValueError("Eine Verbindung ist bereits eingerichtet. Bitte trenne sie zuerst.")
    key = fields.get("webhook")
    if not isinstance(key, str) or not WEBHOOK.fullmatch(key):
        raise ValueError("Bitte verwende die von Talerhörnchen erzeugte Webhook-ID.")
    data["calendarWebhook"] = key


def send(data, payload):
    key = data.get("calendarWebhook")
    if not isinstance(key, str) or not WEBHOOK.fullmatch(key):
        raise ValueError("Bitte richte zuerst die lokale Kalenderverbindung ein.")
    # No Supervisor credentials, proxies, redirects, externally supplied hosts or ports.
    connection = http.client.HTTPConnection("homeassistant", 8123, timeout=5)
    try:
        connection.request("POST", "/api/webhook/" + key, body=json.dumps(payload).encode(),
                           headers={"Content-Type": "application/json"})
        with connection.getresponse() as response:
            # Even an unknown or blocked webhook may return 200. Only the
            # automation can check that the event is actually in the calendar.
            if not 200 <= response.status < 300:
                raise CalendarError("Home Assistant hat die Anfrage abgelehnt. Bitte prüfe die lokale Automation.")
    except (OSError, http.client.HTTPException, ValueError):
        raise CalendarError("Keine Antwort von Home Assistant. Bitte prüfe die lokale Verbindung und den Kalender.") from None
    finally:
        connection.close()


def export(data, fields, current):
    settings, row = reminder_target(data, fields, current)
    reminder = settings.get("cancellation")
    if not reminder or reminder["deadline"] < current.isoformat():
        raise ValueError("Bitte speichere zuerst eine aktuelle Kündigungsfrist.")
    deadline = date.fromisoformat(reminder["deadline"])
    early = ""
    if fields.get("early") is True:
        day = deadline - timedelta(days=reminder["leadDays"])
        if not current <= day < deadline:
            raise ValueError("Der Erinnerungstag ist nicht mehr verfügbar. Bitte öffne die Erinnerung erneut.")
        early = day.isoformat()

    # Retain the former event marker to recognize existing calendar copies.
    tag = hashlib.sha256(("calendar:" + fields["id"]).encode()).hexdigest()[:12]
    send(data, dict(version=1, kind="deadline", provider=" ".join(row["shop"].split())[:100],
                    reference=tag, deadline=deadline.isoformat(), reminder=early))
    settings["calendarCopy"] = dict(via="webhook", dates=[deadline.isoformat()] + ([early] if early else []))
