import re

# Breakage-detection thresholds.
# A drop to zero only alerts when a company was RELIABLY producing postings
# recently, so ordinary off-season zeros never fire. A thrown error always
# alerts (that can never be confused with "no postings").
MIN_HISTORY = 3      # need at least this many recent ok-runs before a zero can flag
WINDOW = 5           # how many recent ok-runs the baseline looks at
MIN_POSITIVE = 3     # of those, how many must be > 0 to call the company "reliable"
GROUP_MIN = 3        # this many companies failing the same way become one line

# Known gap (future upgrade): a scraper whose API silently changes shape but
# still returns HTTP 200 returns 0 without throwing. Off-season its baseline is
# also 0, so this stays (correctly) quiet. Catching that year-round needs raw
# pre-filter counts per scraper; deferred by choice.


def _cause(error):
    """Short label for an error so the same failure groups together:
    "429 Too Many Requests", "ConnectTimeoutError", ..."""
    m = re.search(r"(\d{3}) Client Error: (.+?) for url", error or "")
    if m:
        return f"{m.group(1)} {m.group(2)}"
    m = re.search(r"Caused by (\w+)", error or "")
    if m:
        return m.group(1)
    return (error or "unknown error")[:80]


def _zero_drop(name, postings, baselines):
    """True when a company returned 0 but was reliably producing postings."""
    if postings:
        return False
    counts = baselines.get(name, [])
    positive = [c for c in counts if c > 0]
    return len(counts) >= MIN_HISTORY and len(positive) >= MIN_POSITIVE


def evaluate(outcomes, baselines):
    """Return a list of flags (empty = all healthy)."""
    flags = []
    errors = {}          # cause -> [(name, error)]
    for name, postings, status, error in outcomes:
        if status == "error":
            errors.setdefault(_cause(error), []).append((name, error))
        elif _zero_drop(name, postings, baselines):
            counts = baselines.get(name, [])
            flags.append(f"{name} returned 0 (recent runs had up to {max(counts)})")
    for cause, items in errors.items():
        if len(items) >= GROUP_MIN:
            names = ", ".join(n for n, _ in items)
            flags.append(f"{len(items)} companies failed with {cause}: {names}")
        else:
            flags += [f"{n} errored: {e}" for n, e in items]
    return flags


def should_alert(outcomes, baselines, previous):
    """Send an alert-only email only when something NEWLY broke: a company that
    errors now but didn't last run, or a fresh zero-drop. A failure that just
    continues is still listed in digests, but doesn't email on its own every run.
    `previous` maps company -> its last recorded status ("ok", "error" or None)."""
    for name, postings, status, error in outcomes:
        if status == "error" and previous.get(name) != "error":
            return True
        if status != "error" and _zero_drop(name, postings, baselines):
            return True
    return False
