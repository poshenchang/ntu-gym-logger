from check import check, stuck_stretches


def row(fetched, count=10, mx=100, venue="健身中心"):
    return {"fetched_at": fetched, "venue": venue, "count": str(count), "max": str(mx)}


def test_clean_data_passes():
    # Thu evening -> Fri morning: the overnight closure is not a gap.
    rows = [row("2026-10-29 21:50:00"), row("2026-10-30 06:05:00"), row("2026-10-30 06:55:00")]
    assert check(rows) == []


def test_detects_problems():
    rows = [
        row("2026-10-29 10:00:00"),
        row("2026-10-29 09:00:00"),            # goes backwards
        row("2026-10-29 11:30:00", count=101),  # over max, and 2.5h gap
    ]
    problems = check(rows)
    assert len(problems) == 3


def test_fourth_monday_morning_closure_is_not_a_gap():
    # 2026-10-26 is the fourth Monday of October.
    assert check([row("2026-10-25 17:50:00"), row("2026-10-26 17:05:00")]) == []


def reading(at, count, venue="健身中心"):
    return {"site_updated_at": at, "venue": venue, "count": str(count)}


def test_stuck_stretches():
    frozen = [reading(f"2026-12-08 {h}", 36) for h in ("10:30", "10:50", "11:10", "11:30")]
    moving = [reading("2026-12-08 10:30", 13, "室內游泳池"), reading("2026-12-08 11:30", 14, "室內游泳池")]
    short = [reading("2026-12-07 10:00", 5), reading("2026-12-07 10:50", 5)]  # 50 min: fine
    closed = [reading("2026-12-08 01:00", 0), reading("2026-12-08 05:50", 0)]  # outside opening hours
    stretches = stuck_stretches(frozen + moving + short + closed)
    assert [(v, f"{a:%H:%M}", f"{b:%H:%M}", c, n) for v, a, b, c, n in stretches] == \
        [("健身中心", "10:30", "11:30", 36, 4)]
