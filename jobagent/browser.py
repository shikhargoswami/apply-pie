"""Headless-Chromium helpers for careers sites that render with JS or block plain HTTP clients."""
from __future__ import annotations

import json
import logging
import re
import threading
from urllib.parse import urlencode, urljoin

log = logging.getLogger(__name__)

# Chromium (+ its Playwright driver) is ~250 MB; on the 1 GB server only one may run at a time.
_slots = threading.Semaphore(1)

# --disable-dev-shm-usage: Docker's default 64 MB /dev/shm crashes Chromium on big pages.
LAUNCH_ARGS = ["--disable-blink-features=AutomationControlled", "--no-sandbox", "--disable-dev-shm-usage"]
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")


class _Browser:
    """Context manager yielding a fresh page with realistic browser settings."""

    def __enter__(self):
        from playwright.sync_api import sync_playwright

        _slots.acquire()
        self._pw = self._browser = None
        try:
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(headless=True, args=LAUNCH_ARGS)
            self._ctx = self._browser.new_context(
                user_agent=UA, locale="en-IN", timezone_id="Asia/Kolkata",
                viewport={"width": 1366, "height": 900},
            )
            return self._ctx.new_page()
        except BaseException:  # e.g. Chromium out of memory: give the only slot back, or later searches hang
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *exc):
        try:
            if self._browser:
                self._browser.close()
            if self._pw:
                self._pw.stop()
        finally:
            _slots.release()


class Session:
    """One Chromium page open on a careers site; API calls are made from inside it with fetch(). Opening the
    browser is the slow, memory-heavy part, so a session is reused for all of one company's requests."""

    def __init__(self, origin: str):
        self._browser = _Browser()
        self.page = self._browser.__enter__()
        try:
            self.page.goto(origin, wait_until="domcontentloaded", timeout=45000)
            self.page.wait_for_timeout(2500)  # let any JS challenge set its cookies
        except Exception:
            self.close()
            raise

    def fetch(self, method: str, url: str, body=None, params=None):
        if params:
            url = f"{url}{'&' if '?' in url else '?'}{urlencode(params)}"
        for attempt in range(4):
            try:
                text = self.page.evaluate(
                    """async ([method, url, body]) => {
                        const r = await fetch(url, {method, credentials: 'include',
                            headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
                            body: body ? JSON.stringify(body) : undefined});
                        if (!r.ok) throw new Error('HTTP ' + r.status);
                        return await r.text();
                    }""",
                    [method, url, body],
                )
                return json.loads(text)
            except Exception as e:
                if attempt == 3:
                    raise
                if "HTTP 429" in str(e):  # rate-limited even here (Micron): back off and ask again
                    self.page.wait_for_timeout(20000 * (attempt + 1))
                elif "context was destroyed" in str(e):
                    # Some careers pages redirect themselves after loading (e.g. GE HealthCare), which kills
                    # the request in flight; wait for the new page to settle and ask again.
                    self.page.wait_for_load_state("domcontentloaded", timeout=30000)
                    self.page.wait_for_timeout(2000)
                else:
                    raise

    def close(self) -> None:
        self._browser.__exit__(None, None, None)


def fetch_via_browser(origin: str, method: str, url: str, body=None, params=None):
    """One request from inside a freshly opened careers page."""
    session = Session(origin)
    try:
        return session.fetch(method, url, body, params)
    finally:
        session.close()


def render_links(url: str) -> str:
    """Rendered page's link/iframe/script URLs, newline separated (for ATS discovery)."""
    with _Browser() as page:
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        urls = page.eval_on_selector_all(
            "a[href], iframe[src], script[src]", "els => els.map(e => e.href || e.src)")
        return "\n".join(urls + [page.url])


def scrape_listing(urls: list[str], title_ok, link_pattern: str | None, max_jobs: int = 15,
                   india_in_listing: bool = False) -> list[dict]:
    """Render careers search pages, collect job links whose text matches the role,
    then open each one to grab its text. Returns dicts with title/url/text.

    india_in_listing: the listing card shows the location, so drop non-India cards
    before spending a page load on them."""
    from .matching import is_india

    link_re = re.compile(link_pattern) if link_pattern else None
    out: list[dict] = []
    seen = set()
    with _Browser() as page:
        for url in urls:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            try:
                page.wait_for_load_state("networkidle", timeout=20000)
            except Exception:
                pass
            for _ in range(4):  # trigger lazy-loaded results
                page.mouse.wheel(0, 4000)
                page.wait_for_timeout(1200)

            anchors = page.eval_on_selector_all(
                "a[href]", "els => els.map(a => [a.href, (a.innerText || a.getAttribute('aria-label') || '').trim()])"
            )
            for href, text in anchors:
                first_line = text.split("\n")[0].strip()
                if not first_line or not title_ok(first_line):
                    continue
                if india_in_listing and not is_india(text):
                    continue
                href = urljoin(url, href)
                if (link_re and not link_re.search(href)) or href in seen:
                    continue
                seen.add(href)
                out.append({"title": first_line, "url": href, "text": ""})
            if len(out) >= max_jobs:
                break
        out = out[:max_jobs]

        for job in out:
            try:
                page.goto(job["url"], wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(2000)
                job["text"] = page.inner_text("body")[:20000]
            except Exception as e:  # keep the listing even if the detail page fails
                log.warning("detail page failed %s: %s", job["url"], e)
    return out
