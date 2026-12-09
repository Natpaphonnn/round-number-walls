"""Queued starter for the blinded count (prereg v1.3). Polls every 60 s; starts blinded_count.py when
schedule.decide() says so. Logs to data/meta/blinded_count.log."""
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rnw import config, schedule  # noqa: E402

LOG = config.META / "blinded_count.log"


def log(m):
    with open(LOG, "a") as f:
        f.write(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}Z [waiter] {m}\n")


log(f"waiting: earliest {schedule.EARLIEST:%d %b %H:%M} UTC, deadline {schedule.DEADLINE:%d %b %H:%M} UTC (prereg v1.3)")
last = None
while True:
    miss = schedule.missing_days(config.RAW / "onchain_migrations")
    d = schedule.decide(datetime.now(timezone.utc), not miss)
    if d != last:
        log(f"decision={d} onchain_days_missing={len(miss)}")
        last = d
    if d != "wait":
        break
    time.sleep(60)
mode = "onchain" if d == "onchain" else "union"
log(f"starting blinded_count.py (cohort={mode})")
r = subprocess.run([sys.executable, str(ROOT / "scripts" / "blinded_count.py"), "--cohort", mode],
                   stdout=open(LOG, "a"), stderr=subprocess.STDOUT, cwd=ROOT)
log(f"blinded_count.py exited {r.returncode}")
sys.exit(r.returncode)
