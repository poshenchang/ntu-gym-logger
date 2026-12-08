"""Sanity-check data.csv. Exits non-zero if any problem is found."""

import csv
import sys
from collections import defaultdict
from datetime import datetime, time, timedelta
from pathlib import Path

DATA = Path(__file__).with_name("data.csv")
MAX_GAP = timedelta(hours=1)
STUCK = timedelta(hours=1)


def opening_window(day):
    """Return (open, close) datetimes for a date, Asia/Taipei local time."""
    wd = day.weekday()
    if wd == 6:
        start, end = time(9), time(18)
    elif wd == 5:
        start, end = time(9), time(22)
    elif wd == 0 and 22 <= day.day <= 28:
        # Fourth Monday of the month: gym and pool closed until 17:00.
        start, end = time(17), time(22)
    else:
        start, end = time(6), time(22)
    return datetime.combine(day, start), datetime.combine(day, end)


def open_time_between(a, b):
    """How much opening time lies between datetimes a and b."""
    total = timedelta()
    day = a.date()
    while day <= b.date():
        lo, hi = opening_window(day)
        overlap = min(b, hi) - max(a, lo)
        if overlap > timedelta():
            total += overlap
        day += timedelta(days=1)
    return total


def stuck_stretches(rows, min_length=STUCK):
    """Stretches where a venue's count stays identical for min_length or longer during
    opening hours on one day: the site's counter froze (or the venue was shut) while its
    clock kept updating. Returns [(venue, first, last, count, readings)]."""
    by_venue = defaultdict(list)
    for r in rows:
        t = datetime.strptime(r["site_updated_at"], "%Y-%m-%d %H:%M")
        lo, hi = opening_window(t.date())
        if lo <= t < hi:
            by_venue[r["venue"]].append((t, int(r["count"])))
    out = []
    for venue, seq in by_venue.items():
        start = 0
        for i in range(1, len(seq) + 1):
            if i < len(seq) and seq[i][1] == seq[start][1] and seq[i][0].date() == seq[start][0].date():
                continue
            first, last = seq[start][0], seq[i - 1][0]
            if last - first >= min_length:
                out.append((venue, first, last, seq[start][1], i - start))
            start = i
    return out


def check(rows):
    problems = []
    by_venue = defaultdict(list)
    for i, r in enumerate(rows, start=2):  # line 1 is the header
        try:
            fetched = datetime.strptime(r["fetched_at"], "%Y-%m-%d %H:%M:%S")
            count, mx = int(r["count"]), int(r["max"])
        except (KeyError, ValueError) as e:
            problems.append(f"line {i}: unparseable row ({e})")
            continue
        if not 0 <= count <= mx:
            problems.append(f"line {i}: {r['venue']} count {count} outside 0..{mx}")
        by_venue[r["venue"]].append((i, fetched))

    for venue, seq in by_venue.items():
        for (i0, t0), (i1, t1) in zip(seq, seq[1:]):
            if t1 <= t0:
                problems.append(f"line {i1}: {venue} fetched_at {t1} not after line {i0} ({t0})")
            elif (gap := open_time_between(t0, t1)) > MAX_GAP:
                problems.append(f"line {i1}: {venue} gap of {gap} open time since {t0}")
    return problems


def main():
    with DATA.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    problems = check(rows)
    for p in problems:
        print(p)
    # Not a logger fault, so reported without failing; heatmap.py leaves these readings out.
    for venue, first, last, count, n in stuck_stretches(rows):
        print(f"note: {venue} stuck at {count} from {first:%Y-%m-%d %H:%M} to {last:%H:%M} ({n} readings)")
    print(f"{len(rows)} rows, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
