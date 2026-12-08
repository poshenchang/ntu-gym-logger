"""Render data.csv as a static HTML page: median and peak count per weekday x 30-min slot,
with each slot's distribution shown on click. Data is embedded; no external JS."""

import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median

from check import opening_window, stuck_stretches

DATA = Path(__file__).with_name("data.csv")
OUT = Path(__file__).with_name("docs") / "index.html"
TEMPLATE = Path(__file__).with_name("templates") / "heatmap.html"
VENUES = {"健身中心": "Gym", "室內游泳池": "Pool"}
REFERENCE_MONDAY = date(2024, 1, 1)  # any Monday that isn't a fourth Monday


def slot_of(t):
    return f"{t.hour:02d}:{30 if t.minute >= 30 else 0:02d}"


def aggregate(rows):
    """{venue: {(weekday, slot): [(date, count, optimal), ...]}}, opening hours only,
    leaving out stretches where the site's counter was stuck."""
    stuck = defaultdict(list)
    for venue, first, last, _, _ in stuck_stretches(rows):
        stuck[venue].append((first, last))
    cells = defaultdict(lambda: defaultdict(list))
    for r in rows:
        t = datetime.strptime(r["site_updated_at"], "%Y-%m-%d %H:%M")
        lo, hi = opening_window(t.date())
        if not lo <= t < hi or any(a <= t <= b for a, b in stuck[r["venue"]]):
            continue
        cells[r["venue"]][(t.weekday(), slot_of(t))].append(
            (t.date(), int(r["count"]), int(r["optimal"]))
        )
    return cells


def payload(rows):
    """Everything the page needs, as a JSON-serialisable dict."""
    agg = aggregate(rows)
    stretches = stuck_stretches(rows)
    first = min((d for v in agg.values() for s in v.values() for d, _, _ in s), default=None)
    hours = []
    for wd in range(7):
        lo, hi = opening_window(REFERENCE_MONDAY + timedelta(days=wd))
        hours.append([lo.strftime("%H:%M"), hi.strftime("%H:%M")])

    venues = []
    for name, label in VENUES.items():
        vrows = [r for r in rows if r["venue"] == name]
        latest = vrows[-1] if vrows else None
        cells = {}
        for (wd, slot), samples in sorted(agg.get(name, {}).items()):
            counts = [c for _, c, _ in samples]
            cells[f"{wd}|{slot}"] = {
                "med": median(counts),
                "max": max(counts),
                "n": len(counts),
                "opt": median(o for _, _, o in samples),
                # [days since first sample, count], for the per-slot distribution
                "s": [[(d - first).days, c] for d, c, _ in samples],
            }
        venues.append({
            "name": name,
            "label": label,
            "optimal": int(latest["optimal"]) if latest else None,
            "max": int(latest["max"]) if latest else None,
            "latest": {"at": latest["site_updated_at"], "count": int(latest["count"])} if latest else None,
            # set when the latest reading is part of a stuck stretch
            "stuck_since": next((f"{first:%H:%M}" for v, first, last, _, _ in stretches
                                 if v == name and latest and f"{last:%Y-%m-%d %H:%M}" == latest["site_updated_at"]), None),
            "cells": cells,
        })

    return {
        "first": first.isoformat() if first else None,
        "last": rows[-1]["site_updated_at"] if rows else None,
        "samples": len(rows),
        "stuck": sum(n for *_, n in stretches),
        "hours": hours,
        "venues": venues,
    }


def render(rows):
    data = json.dumps(payload(rows), ensure_ascii=False, separators=(",", ":"))
    return TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", data.replace("</", "<\\/"))


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    with DATA.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(rows), encoding="utf-8")
    print(f"wrote {out} from {len(rows)} rows")


if __name__ == "__main__":
    main()
