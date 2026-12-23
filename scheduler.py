"""Runs the scraper on a schedule inside the Docker container.

RUN_TIMES  times of day to run, comma separated (default "09:00,17:00")
TZ         time zone those times are in (default "America/Toronto")
RUN_ON_START  set to "1" to also run once as soon as the container starts
"""

import os
import time
import traceback
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import main

RUN_TIMES = os.getenv("RUN_TIMES", "09:00,17:00")
TZ = ZoneInfo(os.getenv("TZ", "America/Toronto"))


def next_run(now):
    """The soonest upcoming time in RUN_TIMES after `now`."""
    upcoming = []
    for hm in RUN_TIMES.split(","):
        hour, minute = (int(x) for x in hm.strip().split(":"))
        t = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if t <= now:
            t += timedelta(days=1)
        upcoming.append(t)
    return min(upcoming)


def run_once():
    try:
        main.run()
    except Exception:
        traceback.print_exc()   # one bad run shouldn't stop the schedule


if __name__ == "__main__":
    if os.getenv("RUN_ON_START") == "1":
        run_once()
    while True:
        target = next_run(datetime.now(TZ))
        print(f"Next run at {target:%Y-%m-%d %H:%M %Z}")
        time.sleep(max(0, (target - datetime.now(TZ)).total_seconds()))
        run_once()
