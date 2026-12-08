import json
import re

from heatmap import aggregate, payload, render


def row(at, count, venue="健身中心", optimal=80, mx=161):
    return {"site_updated_at": at, "venue": venue, "count": str(count),
            "optimal": str(optimal), "max": str(mx)}


def test_payload_has_median_peak_and_samples():
    rows = [row("2026-10-29 20:10", 50), row("2026-10-29 20:20", 30), row("2026-11-05 20:05", 70)]
    cell = payload(rows)["venues"][0]["cells"]["3|20:00"]
    assert (cell["med"], cell["max"], cell["n"], cell["opt"]) == (50, 70, 3, 80)
    assert cell["s"] == [[0, 50], [0, 30], [7, 70]]


def test_payload_hours_and_latest():
    p = payload([row("2026-10-29 20:10", 50)])
    assert p["hours"][0] == ["06:00", "22:00"] and p["hours"][6] == ["09:00", "18:00"]
    assert p["venues"][0]["latest"] == {"at": "2026-10-29 20:10", "count": 50}
    assert p["venues"][1]["latest"] is None


def test_ignores_samples_outside_opening_hours():
    # Sunday 19:00 (closed at 18:00) and Thursday 05:30 (opens at 06:00).
    rows = [row("2026-11-01 19:00", 0), row("2026-10-29 05:30", 0)]
    assert aggregate(rows) == {}


def test_render_embeds_data_without_external_scripts():
    page = render([row("2026-10-29 20:10", 50)])
    assert "<script src" not in page
    data = re.search(r'<script id="data" type="application/json">(.*?)</script>', page, re.S).group(1)
    assert json.loads(data)["samples"] == 1


def test_leaves_out_stuck_counter_and_flags_it():
    rows = [row("2026-12-08 09:40", 30)] + [row(f"2026-12-08 {h}", 36) for h in ("10:00", "10:20", "10:40", "11:00")]
    p = payload(rows)
    assert p["stuck"] == 4
    assert set(p["venues"][0]["cells"]) == {"1|09:30"}
    assert p["venues"][0]["stuck_since"] == "10:00"
