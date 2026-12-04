# wdw-calendar

A subscribable iCalendar feed of Walt Disney World events (parties, festivals, runDisney, Disney After Hours,
Moonlight Magic, and festival concert/narrator lineups), built from
[Disney Streamer Network's events calendar](https://disneystreamernetwork.com/events).

**Subscribe:** `webcal://jpoetker.github.io/wdw-calendar/wdw-events.ics`

## How it works

- `.github/workflows/build-calendar.yml` runs every Monday (and on push / manual dispatch).
- It downloads `https://disneystreamernetwork.com/js/events.js` (the static data file behind the events page),
  runs `scripts/build_ics.py`, and deploys `wdw-events.ics` to GitHub Pages.
- Only `resort: "WDW"` events are included; events whose dates are still TBA are skipped.
- Select-night events (e.g. Very Merry Christmas Party) become one all-day entry per night; festivals and race
  weekends become a single multi-day entry; lineups become one entry per act. All entries are marked *free*, not *busy*.
- UIDs are stable hashes, so calendar clients update entries in place instead of duplicating them.
- If fewer than 20 events parse (e.g. the site changes format), the build fails and the previous feed stays live.

## Local run

```sh
pip install -r requirements.txt
curl -fsSL -o events.js https://disneystreamernetwork.com/js/events.js
python3 scripts/build_ics.py events.js wdw-events.ics
```
