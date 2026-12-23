import time
import requests

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; internship-scraper/0.1)",
    "Accept": "application/json",
}
            
def request(method, url, *, retries=3, timeout=20, headers=None, **kwargs):
    headers = headers or DEFAULT_HEADERS
    for attempt in range(retries):
        try:
            response = requests.request(method, url, headers=headers, timeout=timeout, **kwargs)
            response.raise_for_status()
            return response
        except requests.RequestException as error:
            if attempt == retries - 1:   # last try: let the caller see the failure
                raise
            time.sleep(_backoff(error, attempt))

RATE_LIMIT_WAIT = 5    # seconds to wait after a 429 when the server doesn't say
RATE_LIMIT_MAX = 30    # never wait longer than this, so a blocked site fails fast

def _backoff(error, attempt):
    """Seconds to wait before retrying. A 429 (rate limited) waits much longer,
    using the server's Retry-After header when it gives one; a quick retry would
    only hit the limit again."""
    response = getattr(error, "response", None)
    if response is not None and response.status_code == 429:
        try:
            return min(int(response.headers.get("Retry-After", RATE_LIMIT_WAIT)), RATE_LIMIT_MAX)
        except ValueError:      # Retry-After can also be a date; use the default then
            return RATE_LIMIT_WAIT
    return 2 ** attempt

def get(url, **kwargs):
    return request("GET", url, **kwargs)

def post(url, **kwargs):
    return request("POST", url, **kwargs)
            