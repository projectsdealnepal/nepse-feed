# nepse-feed

Self-hosted price feed for the NEPSE Tracker app. `scrape.py` (Python, standard library only)
reads the public latest-prices table from merolagani.com and writes JSON into `data/`:

- `data/feed.json`: latest price and quote for every listed symbol
- `data/history/SYM.json`: daily candles for the symbols in `symbols.txt`
- `data/intraday/SYM.json`: today's price snapshots

A GitHub Actions workflow runs it every 10 minutes during NEPSE hours (Sun-Thu 11:00-15:00 Nepal
time) and commits the result. History starts when the scraper first ran; there is no backfill.
The scraper refuses to publish if it cannot parse the source page. Check the source site's terms
before relying on it.

In the app, set the feed URL to:
`https://raw.githubusercontent.com/projectsdealnepal/nepse-feed/main/data/feed.json`
