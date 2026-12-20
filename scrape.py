#!/usr/bin/env python3
"""Scrape NEPSE latest prices into the JSON feed the app reads. Standard library only.

Writes (relative to --out, default feed/data):
  feed.json                 latest prices + quotes for every listed symbol
  history/<SYM>.json        daily candles [{d,o,h,l,c,v}] for tracked symbols (symbols.txt)
  intraday/<SYM>.json       today's snapshots [{t,p}] for tracked symbols

History builds up from the first run; there is no backfill.
"""
import argparse, json, re, sys, urllib.request
from pathlib import Path

URL = "https://merolagani.com/LatestMarket.aspx"
MAX_HISTORY = 800
ROW = re.compile(r"<tr[^>]*>\s*<td><a[^>]*CompanyDetail\.aspx\?symbol=([A-Z0-9]+)[^>]*>.*?</a></td>(.*?)</tr>", re.S)
CELL = re.compile(r"<td class='text-right'>([^<]*)</td>")
ASOF = re.compile(r"As of (\d{4})/(\d{2})/(\d{2}) (\d{2}:\d{2}:\d{2})")


def fetch(url=URL):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (nepse-tracker personal feed)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def n(s):
    try:
        return float(s.replace(",", "").strip())
    except ValueError:
        return None


def parse(html):
    m = ASOF.search(html)
    if not m:
        raise SystemExit("Could not find the 'As of' timestamp; page layout may have changed.")
    date, time = f"{m[1]}-{m[2]}-{m[3]}", m[4]
    quotes = {}
    for sym, rest in ROW.findall(html):
        c = [n(x) for x in CELL.findall(rest)]
        if len(c) < 6 or c[0] is None or c[0] <= 0:
            continue
        # Columns on the page: LTP, %change, then three prices, then quantity.
        trio = [x for x in c[2:5] if x is not None]
        quotes[sym] = {
            "ltp": c[0], "changePct": c[1], "high": max(trio), "low": min(trio),
            "qty": c[5],
        }
    if len(quotes) < 100:
        raise SystemExit(f"Only parsed {len(quotes)} symbols; refusing to publish (layout change?).")
    return date, time, quotes


def load(p, default):
    try:
        return json.loads(p.read_text())
    except (FileNotFoundError, ValueError):
        return default


def dump(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, separators=(",", ":")) + "\n")


def run(html, out, tracked):
    date, time, quotes = parse(html)
    stamp = f"{date}T{time}+05:45"  # Nepal time
    dump(out / "feed.json", {
        "asOf": date, "updatedAt": stamp,
        "prices": {s: q["ltp"] for s, q in quotes.items()},
        "quotes": quotes,
    })
    for sym in tracked:
        q = quotes.get(sym)
        if not q:
            continue
        hp = out / "history" / f"{sym}.json"
        hist = load(hp, [])
        intra_p = out / "intraday" / f"{sym}.json"
        intra = load(intra_p, {"d": date, "points": []})
        if intra.get("d") != date:
            intra = {"d": date, "points": []}
        if not intra["points"] or intra["points"][-1]["t"] != time[:5]:
            intra["points"].append({"t": time[:5], "p": q["ltp"]})
        pts = [x["p"] for x in intra["points"]]
        candle = {"d": date, "o": intra["points"][0]["p"], "h": max(q["high"], *pts),
                  "l": min(q["low"], *pts), "c": q["ltp"], "v": q["qty"]}
        hist = [h for h in hist if h["d"] != date] + [candle]
        dump(hp, hist[-MAX_HISTORY:])
        dump(intra_p, intra)
    return date, len(quotes)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    here = Path(__file__).parent
    ap.add_argument("--out", type=Path, default=here / "data")
    ap.add_argument("--symbols", type=Path, default=here / "symbols.txt")
    ap.add_argument("--html", type=Path, help="parse this saved page instead of fetching")
    a = ap.parse_args()
    html = a.html.read_text() if a.html else fetch()
    tracked = [x.strip() for x in a.symbols.read_text().split() if x.strip()]
    d, k = run(html, a.out, tracked)
    print(f"ok: {k} symbols as of {d}")
