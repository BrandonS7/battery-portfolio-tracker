# Battery Portfolio Tracker

A single-page dashboard for a portfolio of grid-scale battery storage projects in
Minnesota. Open `dashboard/index.html` in a browser — that's the whole app. No server,
no install, no build step required to view it.

## What it shows

Four tabs:

- **Overview** — headline numbers, four charts (megawatts by milestone stage, sites by
  interconnection status, megawatts landing per quarter, and percent-complete against
  days past target commercial operation date), plus a needs-attention list and filters.
- **All Sites** — every site, sortable by any column.
- **Weather** — a live 7-day forecast per site city. Heat derates battery cells and
  drives cooling load; solar radiation moves co-located generation and grid demand.
- **Build Log** — renders `build-log.md`, the running record of what changed here.

## How to work on it

`dashboard/data.js` is **generated — never edit it by hand.** It holds the site data,
the build log text, and the weather forecast, all baked in so the page works when
opened straight from disk (a `file://` page isn't allowed to read other local files).

To regenerate it after changing the CSV, the build log, or to refresh the forecast:

```bash
python dashboard/build.py
```

That script also stamps a version onto the `data.js` script tag in `index.html`, which
is what stops the browser serving a stale copy. If you change data and the page looks
unchanged, you skipped this step.

## Rules that matter here

- **Every number on screen must trace to the source data.** No plausible-looking
  figures. If something can't be derived from the CSV or the API response, it doesn't
  go on the page.
- **Verify by re-deriving, not by looking.** "It renders" is not "it's correct." Check a
  real total independently before calling a change done.
- **The city geocoding is held to Minnesota on purpose.** City names are ambiguous
  worldwide — an unconstrained lookup put Alexandria in Egypt and Cambridge in England.
  `dashboard/geocode-cache.json` records what was chosen so it's checkable.
- **Append to `build-log.md` when you change something real**, then re-run the build so
  the Build Log tab shows it.

## Data

`data/xcel-battery-portfolio.csv` — 50 sites, 5,045 MW. Site names, locations, and
people in it are fabricated sample data, safe to publish.
