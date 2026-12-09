import json
from datetime import datetime, timezone

from rnw import schedule

T = lambda d, h, m=0: datetime(2026, 12, d, h, m, tzinfo=timezone.utc)   # noqa: E731


def test_waits_before_earliest_even_if_complete():
    assert schedule.decide(T(9, 23, 59), True) == "wait"
    assert schedule.decide(T(9, 18), False) == "wait"


def test_starts_onchain_at_later_of_earliest_and_completion():
    assert schedule.decide(T(10, 0, 1), True) == "onchain"          # complete before 00:01 -> 00:01
    assert schedule.decide(T(10, 3), False) == "wait"               # incomplete after 00:01 -> keep waiting
    assert schedule.decide(T(10, 5, 30), True) == "onchain"         # completes 05:30 -> start then
    assert schedule.decide(T(10, 11, 59), True) == "onchain"


def test_union_only_at_or_after_deadline_and_incomplete():
    assert schedule.decide(T(10, 11, 59), False) == "wait"
    assert schedule.decide(T(10, 12, 0), False) == "union"
    assert schedule.decide(T(10, 12, 0), True) == "onchain"


def test_missing_days_requires_v12_parser(tmp_path):
    for d in schedule.DAYS:
        (tmp_path / f"{d:%Y-%m-%d}.parquet").write_bytes(b"x")
        (tmp_path / f"{d:%Y-%m-%d}.json").write_text(json.dumps({"parser": "v1.2"}))
    assert schedule.missing_days(tmp_path) == [] and len(schedule.DAYS) == 92
    (tmp_path / "2026-09-17.json").write_text(json.dumps({"parser": "v1.0"}))
    (tmp_path / "2026-10-31.parquet").unlink()
    (tmp_path / "2026-08-05.json").write_text("{corrupt")
    assert schedule.missing_days(tmp_path) == ["2026-08-05", "2026-09-17", "2026-10-31"]


def test_waiter_and_blinded_count_use_the_rule():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    w = (root / "scripts" / "wait_and_run_blinded.py").read_text()
    b = (root / "scripts" / "blinded_count.py").read_text()
    assert "schedule.decide" in w and '"--cohort", mode' in w
    assert "schedule.missing_days" in b and 'args.cohort == "union"' in b
