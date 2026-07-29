# Battery Portfolio Tracker

A single-page dashboard for a portfolio of grid-scale battery storage projects in
Minnesota — 50 sites, 5,045 MW. It answers one question: **where does this portfolio
stand, and what needs attention today?**

## Run it

```bash
open dashboard/index.html
```

That's it. Double-click the file. No server, no install, no build step, no network — the
data is baked in.

## What's in it

Four tabs:

| Tab | What it's for |
|---|---|
| **Overview** | Headline numbers, four charts, a needs-attention list, and filters |
| **All Sites** | All 50 sites, sortable by any column |
| **Weather** | A live 7-day forecast per site city |
| **Build Log** | Renders `build-log.md` — the running story of this project |

The Overview reads top to bottom as one story: **where they stand** (megawatts by
milestone stage) → **what's landing when** (megawatts per quarter, split on-track vs at
risk) → **what's slipping** (percent complete against days past the target commercial
operation date) → **what's blocking it** (sites by interconnection status).

### What "at risk" means

Stated on the page too, so it's checkable rather than mysterious. A site is flagged if
**any** of these is true:

- its target commercial operation date has passed and it isn't energized
- it has 3 or more open issues
- it's past 60% complete while the interconnection agreement is still pending

### Why a battery portfolio has a weather tab

Heat derates cells and drives cooling load; solar radiation moves both co-located
generation and grid demand. The forecast comes from [Open-Meteo](https://open-meteo.com) —
free, no API key, no signup.

## Change the data

Edit `data/xcel-battery-portfolio.csv`, then:

```bash
python dashboard/build.py
```

**`dashboard/data.js` is generated — never edit it by hand.** The build script rewrites
it from the CSV, bakes in `build-log.md`, pulls a fresh forecast, and stamps a version
onto the `data.js` script tag in `index.html`. That version stamp is what stops your
browser serving a cached copy. If you change the data and the page looks identical, you
skipped the build.

Requires Python 3 and the standard library only — no packages to install.

### Two things the build script does that are easy to miss

- **City lookups are pinned to Minnesota.** City names are ambiguous worldwide: an
  unconstrained lookup put Alexandria in Egypt, Cambridge in England, and Montevideo in
  Uruguay — and reported success while doing it. Resolved coordinates are recorded in
  `dashboard/geocode-cache.json` so the choices stay checkable. Delete that file to force
  a fresh lookup.
- **If the live forecast fails, it falls back** to the saved sample response in
  `data/weather-api-fallback.json` and labels the data as a fallback rather than passing
  it off as live. The build never fails because a network call did.

## Data

`data/xcel-battery-portfolio.csv` — 50 Minnesota sites with megawatt rating, milestone
stage, interconnection status, target commercial operation date, percent complete, open
issue count, and assigned project manager.

**All site names, locations, and people in this file are fabricated sample data.**

## License

Not yet chosen — treat as all rights reserved for now.
