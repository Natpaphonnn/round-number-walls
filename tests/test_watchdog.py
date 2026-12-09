from pathlib import Path


def test_watchdog_rules_present():
    s = (Path(__file__).resolve().parents[1] / "scripts" / "onchain_watchdog.py").read_text()
    assert "MAX_RESTARTS = 5" in s and "schedule.missing_days" in s and "rpc_answers" in s
    assert "status_note" in s and "print(" not in s          # logs only; never prints the URL
