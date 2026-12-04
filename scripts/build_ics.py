#!/usr/bin/env python3
"""Convert Disney Streamer Network's events.js into a Walt Disney World .ics feed.

Usage:
    python3 build_ics.py <events.js | events.json> <out.ics>

Input may be the raw https://disneystreamernetwork.com/js/events.js file
(a `window.DSN_EVENTS = [...]` JS literal) or plain JSON of that array.
"""
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone

import json5  # pip install json5  (events.js uses unquoted JS object keys)

CAL_NAME = "Walt Disney World Events"
SOURCE = "https://disneystreamernetwork.com/events"
TICKET = {
    "separate": "Separate ticket required",
    "included": "Included with park admission",
    "none": "No ticket needed",
}


def load_events(path: str) -> list[dict]:
    text = open(path, encoding="utf-8").read()
    if text.lstrip().startswith("["):
        return json.loads(text)
    m = re.search(r"window\.DSN_EVENTS\s*=\s*(\[.*?\n\]);", text, re.S)
    if not m:
        raise SystemExit("Could not find window.DSN_EVENTS in input")
    return json5.loads(m.group(1))


def esc(s: str) -> str:
    return (s.replace("\\", "\\\\").replace(";", "\\;")
             .replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n"))


def fold(line: str) -> str:
    """RFC 5545 line folding at 75 octets, never splitting a UTF-8 sequence."""
    out, cur, size = [], "", 0
    limit = 75
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > limit:
            out.append(cur)
            cur, size, limit = " ", 1, 75
        cur += ch
        size += n
    out.append(cur)
    return "\r\n".join(out)


def d(s: str) -> date:
    return date.fromisoformat(s)


def uid(*parts: str) -> str:
    h = hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:20]
    return f"{h}@wdw-events.dsn-feed"


def vevent(summary, start, end_inclusive, desc, location, url, categories, stamp, key):
    lines = [
        "BEGIN:VEVENT",
        f"UID:{uid(key, start.isoformat())}",
        f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
        f"DTEND;VALUE=DATE:{end_inclusive + timedelta(days=1):%Y%m%d}",
        f"SUMMARY:{esc(summary)}",
        f"LOCATION:{esc(location)}",
        f"DESCRIPTION:{esc(desc)}",
        f"CATEGORIES:{esc(categories)}",
        "TRANSP:TRANSPARENT",  # all-day info events shouldn't block your calendar as busy
    ]
    if url:
        lines.append(f"URL:{url}")
    lines.append("END:VEVENT")
    return lines


def describe(e: dict) -> str:
    parts = [e.get("note", "")]
    t = TICKET.get(e.get("ticket", ""))
    if e.get("free"):
        t = "Free (registration required)"
    if t:
        parts.append(t)
    if e.get("priceLow"):
        hi = e.get("priceHigh")
        parts.append(f"Tickets ${e['priceLow']}" + (f"–${hi}" if hi and hi != e["priceLow"] else ""))
    if e.get("url"):
        parts.append(e["url"])
    parts.append(f"Source: {SOURCE}")
    return "\n\n".join(p for p in parts if p)


def build(events: list[dict]) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Jeff//DSN WDW Events//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{CAL_NAME}",
        "X-WR-CALDESC:Walt Disney World parties\\, festivals\\, runDisney and after-hours events "
        "from Disney Streamer Network. Confirm details with Disney.",
        "X-WR-TIMEZONE:America/New_York",
        "REFRESH-INTERVAL;VALUE=DURATION:P1D",
        "X-PUBLISHED-TTL:P1D",
    ]
    count = 0
    for e in events:
        if e.get("resort") != "WDW" or e.get("tba") or not e.get("start"):
            continue
        name, park = e["name"], e.get("park", "")
        location = f"{park}, Walt Disney World" if park and park != "Walt Disney World" else "Walt Disney World"
        cat = e.get("type", "Event")
        desc = describe(e)
        key = f"{name}|{park}"
        if e.get("dates"):  # select-night events: one all-day entry per night
            for day in e["dates"]:
                out += vevent(name, d(day), d(day), desc, location, e.get("url"), cat, stamp, key)
                count += 1
        else:  # continuous range (festival, season, race weekend, refurb)
            out += vevent(name, d(e["start"]), d(e["end"] or e["start"]), desc, location,
                          e.get("url"), cat, stamp, key)
            count += 1
        for act in e.get("lineup", []):  # concert / narrator lineups
            title = re.sub(r"^\W+", "", e.get("lineupTitle", "")).split(" —")[0].strip() or "Lineup"
            new = " (NEW)" if act.get("n") else ""
            adesc = "\n\n".join(p for p in [e.get("lineupNote", ""), f"Part of {name}.", f"Source: {SOURCE}"] if p)
            out += vevent(f"{title}: {act['act']}{new}", d(act["f"]), d(act["t"]), adesc, location,
                          e.get("url"), cat, stamp, f"{key}|lineup|{act['act']}")
            count += 1
    out.append("END:VCALENDAR")
    return "\r\n".join(fold(l) for l in out) + "\r\n", count


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    ics, n = build(load_events(sys.argv[1]))
    with open(sys.argv[2], "w", encoding="utf-8", newline="") as f:
        f.write(ics)
    print(f"wrote {n} events to {sys.argv[2]}")
