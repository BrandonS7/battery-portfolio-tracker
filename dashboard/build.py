"""Regenerate dashboard/data.js from the portfolio CSV.

Why this exists: the dashboard is a plain HTML file opened straight off disk
(file://), and browsers won't let a file:// page read another local file. So the
CSV gets baked into a small JavaScript file instead. Re-run this whenever the CSV
changes -- never hand-edit data.js.

    python dashboard/build.py
"""

import csv
import hashlib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "xcel-battery-portfolio.csv"
BUILD_LOG_PATH = ROOT / "build-log.md"
OUT_PATH = ROOT / "dashboard" / "data.js"
PAGE_PATH = ROOT / "dashboard" / "index.html"

# Live weather feed (Open-Meteo: free, no key, no signup).
GEOCODE_CACHE = ROOT / "dashboard" / "geocode-cache.json"
WEATHER_FALLBACK = ROOT / "data" / "weather-api-fallback.json"
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
FORECAST_DAYS = 7
# Every site in this portfolio is in Minnesota. City names alone are ambiguous
# worldwide, so the geocoder is held to this state.
STATE = "Minnesota"

# Pipeline order, earliest stage to latest. The charts need this because
# "Commissioning" sorts before "Site Control" alphabetically but comes after it
# in real life.
STAGE_ORDER = [
    "Site Control",
    "Interconnection Application",
    "Interconnection Study",
    "Permitting",
    "Engineering & Design",
    "Procurement",
    "Construction - Civil",
    "Construction - Electrical",
    "Commissioning",
    "Energization",
    "Operating",
]

# Interconnection progression, not submitted through energized.
INTERCONNECT_ORDER = [
    "Not Submitted",
    "Application Submitted",
    "System Impact Study",
    "Facilities Study",
    "Interconnection Agreement Executed",
    "Energized",
]

# Numeric columns, so the charts get numbers instead of strings.
NUMERIC = {"mw": int, "pct_complete": int, "open_issues": int}


def load_sites():
    with CSV_PATH.open(newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))

    for row in rows:
        for field, cast in NUMERIC.items():
            row[field] = cast(row[field])

    unknown_stages = {r["milestone_stage"] for r in rows} - set(STAGE_ORDER)
    unknown_status = {r["interconnection_status"] for r in rows} - set(INTERCONNECT_ORDER)
    if unknown_stages or unknown_status:
        # Fail loudly rather than silently dropping a site off a chart.
        raise SystemExit(
            f"CSV has values this script doesn't know how to order.\n"
            f"  stages:   {sorted(unknown_stages)}\n"
            f"  statuses: {sorted(unknown_status)}"
        )

    return rows


def load_build_log():
    """The Build Log tab shows build-log.md. A page opened straight off disk can't
    read another local file, so the text gets baked in here the same way the site
    data does. Edit build-log.md as a plain file, then re-run this script."""
    if not BUILD_LOG_PATH.exists():
        return "# Build Log\n\nNothing logged yet."
    return BUILD_LOG_PATH.read_text(encoding="utf-8")


def _get_json(url, params, timeout=25):
    """One HTTP GET, JSON back. Params are URL-encoded so city names with spaces work."""
    full = f"{url}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(full, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def geocode_cities(cities):
    """City name -> {lat, lon}. The forecast service only speaks coordinates.

    Results are cached to disk: the lookup is the guessy part (there's a Mankato in
    more than one state), so we record what it picked once and stop re-asking.
    Delete geocode-cache.json to force a re-lookup.
    """
    cache = {}
    if GEOCODE_CACHE.exists():
        cache = json.loads(GEOCODE_CACHE.read_text(encoding="utf-8"))

    missing = [c for c in cities if c not in cache]
    for city in missing:
        try:
            # Ask for the full match list, not one. "Alexandria" alone returns Egypt;
            # "Cambridge" returns England; "Austin" returns Texas. The portfolio is
            # entirely Minnesota, so pick the Minnesota match explicitly.
            # count has to be generous: Monticello, MN ranks ~50th by population.
            # ("country" is passed but this endpoint ignores it -- Italy and Australia
            # still come back. The state filter below is what actually holds.)
            data = _get_json(GEOCODE_URL, {
                "name": city, "count": 100, "country": "US",
                "language": "en", "format": "json",
            }, timeout=15)
            results = data.get("results") or []
            hit = next((r for r in results if r.get("admin1") == STATE), None)
            if hit is None and results:
                hit = results[0]
                print(f"  ! no {STATE} match for {city} -- fell back to "
                      f"{hit.get('admin1')}, {hit.get('country')}")
            if hit:
                cache[city] = {
                    "lat": hit["latitude"],
                    "lon": hit["longitude"],
                    # Kept so a wrong-state match is visible rather than silent.
                    "state": hit.get("admin1"),
                }
        except Exception as exc:
            print(f"  ! geocode failed for {city}: {exc}")

    if missing:
        GEOCODE_CACHE.write_text(json.dumps(cache, indent=2, sort_keys=True), encoding="utf-8")

    off = sorted({c: v["state"] for c, v in cache.items()
                  if c in cities and v.get("state") != "Minnesota"}.items())
    if off:
        print(f"  ! geocoded outside Minnesota (check these): {off}")

    return {c: cache[c] for c in cities if c in cache}


def fetch_weather(sites):
    """Live 7-day forecast per site city — temperature and solar radiation.

    Why a battery portfolio cares: heat derates cells and drives cooling load, and
    solar radiation moves both co-located generation and grid demand.

    If the live call fails for any reason we fall back to the sample response in
    exercise-files/shared/ and label it as such. Never block the build on a network.
    """
    cities = sorted({s["city"] for s in sites})
    try:
        coords = geocode_cities(cities)
        if not coords:
            raise RuntimeError("no cities geocoded")

        ordered = sorted(coords)
        data = _get_json(FORECAST_URL, {
            "latitude": ",".join(str(coords[c]["lat"]) for c in ordered),
            "longitude": ",".join(str(coords[c]["lon"]) for c in ordered),
            "daily": "temperature_2m_max,temperature_2m_min,shortwave_radiation_sum,precipitation_sum",
            "temperature_unit": "fahrenheit",
            "timezone": "America/Chicago",
            "forecast_days": FORECAST_DAYS,
        })
        # A single coordinate returns an object; several return a list. Normalize.
        blocks = data if isinstance(data, list) else [data]
        if len(blocks) != len(ordered):
            raise RuntimeError(f"asked for {len(ordered)} cities, got {len(blocks)} back")

        by_city = {}
        for city, block in zip(ordered, blocks):
            daily = block["daily"]
            by_city[city] = {
                "state": coords[city].get("state"),
                "days": daily["time"],
                "tempMax": daily["temperature_2m_max"],
                "tempMin": daily["temperature_2m_min"],
                "radiation": daily["shortwave_radiation_sum"],
                "precip": daily["precipitation_sum"],
            }

        return {
            "source": "live",
            "provider": "Open-Meteo",
            "asOf": blocks[0]["daily"]["time"][0],
            "units": {"temp": "°F", "radiation": "MJ/m²", "precip": "mm"},
            "byCity": by_city,
        }

    except Exception as exc:
        print(f"  ! live weather unavailable ({exc}) -- using the sample response instead")
        try:
            sample = json.loads(WEATHER_FALLBACK.read_text(encoding="utf-8"))
        except Exception:
            return {"source": "unavailable", "byCity": {}}
        return {
            "source": "fallback",
            "provider": "Open-Meteo (saved sample)",
            "asOf": sample.get("hourly", {}).get("time", ["?"])[0][:10],
            "units": {"temp": "°F", "radiation": "W/m²"},
            "byCity": {},
            "sample": sample,
        }


def stamp_page_version():
    """Point index.html at data.js?v=<hash of the data>.

    Browsers cache data.js aggressively, so without this you re-run the script,
    reload the page, and still see the old numbers. Changing the query string makes
    the browser treat it as a new file. The hash only changes when the data does.
    """
    version = hashlib.sha256(OUT_PATH.read_bytes()).hexdigest()[:12]
    page = PAGE_PATH.read_text(encoding="utf-8")
    updated, count = re.subn(
        r'(<script src="data\.js)(\?v=[^"]*)?(")',
        rf'\1?v={version}\3',
        page,
        count=1,
    )
    if count != 1:
        print("  ! couldn't find the data.js script tag in index.html -- skipped cache stamp")
        return
    if updated != page:
        PAGE_PATH.write_text(updated, encoding="utf-8")
    return version


def main():
    sites = load_sites()
    build_log = load_build_log()
    weather = fetch_weather(sites)
    payload = {
        "generatedFrom": CSV_PATH.name,
        "stageOrder": STAGE_ORDER,
        "interconnectOrder": INTERCONNECT_ORDER,
        "sites": sites,
        "buildLog": build_log,
        "weather": weather,
    }

    OUT_PATH.write_text(
        "// GENERATED FILE -- do not edit by hand.\n"
        "// Run `python dashboard/build.py` to regenerate from the CSV.\n"
        f"const PORTFOLIO = {json.dumps(payload, indent=2)};\n",
        encoding="utf-8",
    )

    stamp_page_version()

    total_mw = sum(s["mw"] for s in sites)
    entries = build_log.count("\n## ")
    print(
        f"Wrote {OUT_PATH.relative_to(ROOT)}: {len(sites)} sites, {total_mw:,} MW, "
        f"build log {len(build_log):,} chars / {entries} entries, "
        f"weather {weather['source']} ({len(weather.get('byCity', {}))} cities)"
    )


if __name__ == "__main__":
    main()
