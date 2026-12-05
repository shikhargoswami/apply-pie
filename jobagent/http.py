"""Polite HTTP client used by every source.

Anti-blocking strategy, in order:
1. Call the JSON endpoints that the official careers pages themselves call
   (Workday CXS, Greenhouse/Lever/SmartRecruiters board APIs, Oracle HCM ...).
   These are meant for public consumption and rarely sit behind bot walls.
2. Send real-browser headers, throttle per host, retry with exponential
   backoff + jitter, and honour Retry-After on 429/503.
3. If a host answers 401/403 (a bot wall), replay the request from inside a real
   headless Chromium page on the careers site (see browser.fetch_via_browser).
   A 429 ("too many requests") means slow down: the search paces requests and retries the company
   at the end; only a company still refused then uses the browser (each Chromium is ~250 MB on the
   1 GB server, so never during the main pass).
"""
from __future__ import annotations

import logging
import random
import threading
import time
from urllib.parse import urlparse

import httpx

log = logging.getLogger(__name__)

USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15",
]

BLOCKED_STATUSES = {401, 403, 429}
RETRY_STATUSES = {429, 500, 502, 503, 504}
MIN_INTERVAL_PER_HOST = 0.6  # seconds between requests to the same host
# Platforms that rate-limit per client IP across all their customers' sites: requests to any of them share
# one pace. Workday answered ~100 requests/min (each tenant paced separately) with 429s for 48 companies.
SHARED_PACE = {"myworkdayjobs.com": 1.0}


class Blocked(Exception):
    pass


OUT_OF_TIME = "out of time: searched again for the next email"


class Http:
    def __init__(self, timeout: float = 25.0, retries: int = 3):
        self.retries = retries
        self.client = httpx.Client(timeout=timeout, follow_redirects=True)
        self._last_hit: dict[str, float] = {}
        self.browser_on_rate_limit = False  # set only for the final retry of still-limited companies
        self._session = None  # (origin, browser.Session) reused during that retry
        self._lock = threading.Lock()
        self.deadline: float | None = None  # epoch seconds: past it, every request fails (the email cut-off)

    def _headers(self, extra: dict | None) -> dict:
        h = {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-IN,en;q=0.9",
        }
        if extra:
            h.update(extra)
        return h

    def _throttle(self, url: str) -> None:
        host = urlparse(url).netloc
        host = next((d for d in SHARED_PACE if host == d or host.endswith("." + d)), host)
        interval = SHARED_PACE.get(host, MIN_INTERVAL_PER_HOST)
        while True:
            with self._lock:
                wait = self._last_hit.get(host, 0) + interval - time.monotonic()
                if wait <= 0:
                    self._last_hit[host] = time.monotonic()
                    return
            time.sleep(wait + random.uniform(0, 0.3))

    def request(self, method: str, url: str, *, json_body=None, params=None,
                headers: dict | None = None, browser_origin: str | None = None) -> httpx.Response | dict:
        if self.deadline is not None and time.time() >= self.deadline:
            raise Blocked(OUT_OF_TIME)
        if self.browser_on_rate_limit and self._session and self._session[0] == browser_origin:
            return self._session[1].fetch(method, url, json_body, params)  # this company already needed it
        last_exc: Exception | None = None
        for attempt in range(self.retries + 1):
            self._throttle(url)
            try:
                r = self.client.request(method, url, json=json_body, params=params,
                                        headers=self._headers(headers))
            except httpx.HTTPError as e:
                last_exc = e
            else:
                if r.status_code < 400:
                    return r
                if r.status_code not in RETRY_STATUSES and r.status_code not in BLOCKED_STATUSES:
                    r.raise_for_status()
                last_exc = httpx.HTTPStatusError(f"HTTP {r.status_code}", request=r.request, response=r)
                if r.status_code in {401, 403} or (r.status_code == 429 and self.browser_on_rate_limit):
                    break  # retrying won't help; go to the browser fallback
                retry_after = r.headers.get("Retry-After", "")
                if retry_after.isdigit():
                    time.sleep(min(int(retry_after), 60))
            time.sleep((2 ** attempt) + random.uniform(0, 1))

        rate_limited = getattr(getattr(last_exc, "response", None), "status_code", None) == 429
        if browser_origin and (not rate_limited or self.browser_on_rate_limit):
            from . import browser
            if rate_limited:  # the final retry: one browser page per company, reused for all its requests
                return self._browser_session(browser_origin).fetch(method, url, json_body, params)

            log.info("Falling back to headless browser for %s", url)
            self.close_browser()  # a rescue page may hold the only Chromium slot; waiting on it would hang forever
            return browser.fetch_via_browser(browser_origin, method, url, json_body, params)
        raise Blocked(str(last_exc))

    def _browser_session(self, origin: str):
        from . import browser
        if not self._session or self._session[0] != origin:
            self.close_browser()  # at most one Chromium at a time
            self._session = (origin, browser.Session(origin))
        return self._session[1]

    def close_browser(self) -> None:
        if self._session:
            session, self._session = self._session[1], None
            session.close()

    def get_json(self, url: str, **kw):
        r = self.request("GET", url, **kw)
        return r if isinstance(r, (dict, list)) else r.json()

    def post_json(self, url: str, body: dict, **kw):
        r = self.request("POST", url, json_body=body,
                         headers={"Content-Type": "application/json"}, **kw)
        return r if isinstance(r, (dict, list)) else r.json()
