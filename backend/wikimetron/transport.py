"""Bounded shared transport for public Wikimedia read endpoints."""

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import os
from threading import Lock
import time
from urllib.parse import urlsplit

import requests

USER_AGENT = os.getenv("WIKIPEDIA_USER_AGENT") or "WikiRepere/0.1 (https://github.com/p5ykomat)"
_gate = Lock()
_cooldown = {}
_host_locks = {}


class SourceError(Exception):
    def __init__(self, status, code=None, retry_after=0):
        self.status = status
        self.code = code
        self.retry_after = retry_after
        super().__init__(f"Wikimedia HTTP {status}" + (f" ({code})" if code else ""))


def retry_delay(header, fallback=5):
    if header:
        try:
            return max(0, int(header))
        except ValueError:
            try:
                return max(0, (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds())
            except (TypeError, ValueError, OverflowError):
                pass
    return fallback


def request_json(url, *, params=None, body=None, missing_is_empty=False, response_type=dict,
                 attempts=3, timeout=(5, 18)):
    """Retry short interruptions and share longer rate-limit pauses across jobs."""
    hostname = urlsplit(url).hostname
    with _gate:
        host_lock = _host_locks.setdefault(hostname, Lock())
    for attempt in range(attempts):
        wait = 0
        with host_lock:
            remaining = _cooldown.get(hostname, 0) - time.monotonic()
            if remaining > 10:
                raise SourceError(429, "cooldown", round(remaining))
            if remaining > 0:
                time.sleep(remaining)
            try:
                response = requests.request(
                    "POST" if body is not None else "GET",
                    url, params=params, json=body, timeout=timeout,
                    headers={"User-Agent": USER_AGENT, "Api-User-Agent": USER_AGENT, "Accept": "application/json"},
                )
            except requests.RequestException:
                error = SourceError(503, "network")
            else:
                status = response.status_code
                if status == 404 and missing_is_empty:
                    return None
                if 200 <= status < 300:
                    try:
                        data = response.json()
                    except ValueError:
                        raise SourceError(502, "invalid_json") from None
                    if not isinstance(data, response_type):
                        raise SourceError(502, "invalid_response")
                    if not isinstance(data, dict) or "error" not in data:
                        return data
                    details = data["error"]
                    code = details.get("code") if isinstance(details, dict) else None
                    status = 503 if code in {"maxlag", "readonly", "ratelimited"} else 422
                else:
                    code = None
                if status in {429, 500, 502, 503, 504}:
                    wait = retry_delay(response.headers.get("Retry-After"), 2 ** (attempt + 1))
                if status == 429 or code in {"maxlag", "ratelimited", "readonly"}:
                    wait = max(1, retry_delay(response.headers.get("Retry-After"), max(5, wait)))
                    _cooldown[hostname] = time.monotonic() + wait
                error = SourceError(status, code, wait)
        if error.status not in {429, 500, 502, 503, 504} or attempt == attempts - 1 or wait > 10:
            raise error
        if error.status != 429 and error.code not in {"maxlag", "ratelimited", "readonly"}:
            time.sleep(wait or 2 ** attempt)
