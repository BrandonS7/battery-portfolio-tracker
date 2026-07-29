# Build Log

The running record of what changes in this project. The dashboard's Build Log tab
renders this file, so the history lives inside the tool it describes.

---

## July 28, 2026 — Moved to its own home
Graduated the tracker out of the folder it was built in and into this project, on its own
public repo. What came across: the dashboard, the build script, the sample portfolio data,
and the habit of keeping this log. What stayed behind: everything personal and everything
about the business that built it.
Decided to generate `dashboard/data.js` here rather than copy it over, because a copied
copy would have hidden a broken path — the page would have rendered perfectly off stale
baked-in data even if the build script were pointing at nothing.
Learned that the offline weather fallback was missing from the move list. The build script
reads it when the live forecast stalls, so leaving it behind would have broken the safety
net in exactly the situation it exists for. Caught it while planning the order, not after.
