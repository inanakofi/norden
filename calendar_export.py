"""Encode household events as iCalendar without changing their local wall time."""

from datetime import date, datetime, timedelta


def escape_text(value):
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def fold(line):
    chunks = []
    part = ""
    used = 0
    for character in line:
        size = len(character.encode("utf-8"))
        if used + size > 75:
            chunks.append(part)
            part, used = " ", 1
        part += character
        used += size
    chunks.append(part)
    return "\r\n".join(chunks)


def encode_calendar(events, calendar_id, name="Norden household"):
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Norden//Household Calendar//EN",
        "CALSCALE:GREGORIAN",
        f"X-WR-CALNAME:{escape_text(name)}",
    ]
    for event in events:
        day = date.fromisoformat(event["day"])
        lines.extend((
            "BEGIN:VEVENT",
            f"UID:{calendar_id}-{event['id']}@norden.local",
            datetime.fromisoformat(event["updated_at"]).strftime("DTSTAMP:%Y%m%dT%H%M%SZ"),
            f"SUMMARY:{escape_text(event['name'])}",
            f"CATEGORIES:{escape_text(event['kind'])}",
        ))
        if event["start_time"]:
            time = event["start_time"].replace(":", "")
            lines.extend((f"DTSTART:{day:%Y%m%d}T{time}00", "DURATION:PT1H"))
        else:
            lines.extend((f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}"))
        if event["notes"]:
            lines.append(f"DESCRIPTION:{escape_text(event['notes'])}")
        if event["repeat"] != "none":
            lines.append(f"RRULE:FREQ={event['repeat'].upper()}")
        if event["reminder"] or (isinstance(event, dict) and event.get("remind_on_day")):
            minutes = event["reminder"]
            trigger = "PT0M" if minutes == 0 else f"-P{minutes // 1440}D" if minutes % 1440 == 0 else f"-PT{minutes}M"
            lines.extend(("BEGIN:VALARM", f"TRIGGER:{trigger}", "ACTION:DISPLAY",
                          f"DESCRIPTION:{escape_text(event['name'])}", "END:VALARM"))
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return ("\r\n".join(map(fold, lines)) + "\r\n").encode("utf-8")
