"""Crash watcher for the on-chain enumeration. If the process exits before all 92 v1.2 day files exist:
wait until the RPC answers, restart scripts/onchain_cohort.py (it resumes from saved day files); at most 5
restarts. Each restart is logged in notes/STATUS.md and data/meta/onchain_cohort.log. Never prints the RPC URL."""
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rnw import config, schedule  # noqa: E402

MAX_RESTARTS = 5
LOG = config.META / "onchain_cohort.log"
STATUS = ROOT / "notes" / "STATUS.md"


def now():
    return datetime.now(timezone.utc)


def log(m):
    with open(LOG, "a") as f:
        f.write(f"{now():%Y-%m-%d %H:%M:%S}Z [watchdog] {m}\n")


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def running_pids():
    r = subprocess.run(["pgrep", "-f", "python scripts/onchain_cohort.py"], capture_output=True, text=True)
    return [int(x) for x in r.stdout.split()]


def rpc_answers():
    url, _, _ = config.solana_rpc()
    try:
        r = requests.post(url, json={"jsonrpc": "2.0", "id": 1, "method": "getSlot", "params": []}, timeout=15)
        return r.status_code == 200 and "result" in r.json()
    except Exception:
        return False


def status_note(line):
    s = STATUS.read_text() if STATUS.exists() else ""
    head = "## On-chain enumeration restarts (watchdog)"
    if head not in s:
        s = s.rstrip() + f"\n\n{head}\n"
    STATUS.write_text(s.rstrip() + f"\n- {line}\n")


pid = int(sys.argv[1]) if len(sys.argv) > 1 else (running_pids() or [0])[0]
restarts = 0
log(f"watching pid {pid}; max {MAX_RESTARTS} restarts")
while True:
    while (pid and alive(pid)) or running_pids():
        if not (pid and alive(pid)):
            pid = running_pids()[0]
        time.sleep(30)
    miss = schedule.missing_days(config.RAW / "onchain_migrations")
    if not miss:
        log("enumeration finished: all 92 day files present (parser v1.2); watchdog exits")
        break
    if restarts >= MAX_RESTARTS:
        msg = f"{now():%d %b %H:%M} UTC: enumeration exited with {len(miss)} day(s) missing; restart limit ({MAX_RESTARTS}) reached, NOT restarted"
        log(msg); status_note(msg)
        break
    t0 = now()
    while not rpc_answers():
        time.sleep(30)
    restarts += 1
    p = subprocess.Popen([sys.executable, str(ROOT / "scripts" / "onchain_cohort.py")], cwd=ROOT,
                         stdout=open(LOG, "a"), stderr=subprocess.STDOUT, start_new_session=True)
    pid = p.pid
    waited = (now() - t0).total_seconds() / 60
    msg = (f"{now():%d %b %H:%M} UTC: enumeration exited with {len(miss)} day(s) missing; restart {restarts}/{MAX_RESTARTS} "
           f"(waited {waited:.0f} min for the RPC), resuming from saved day files")
    log(msg); status_note(msg)
