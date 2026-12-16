"""Small, safe JSON fetcher shared by the scripts.

Everything coming back from an external API is untrusted input, so the fetch
has a timeout, a size limit, a content-type check and retries for flaky
networks. Callers still validate every record before using it.
"""

from __future__ import annotations

import json
import time
from typing import Any

import requests

DEFAULT_TIMEOUT = 10  # seconds
MAX_BYTES = 5 * 1024 * 1024  # 5 MB is plenty for these datasets
RETRIES = 3


class FetchError(RuntimeError):
    """The API could not be reached or did not return usable JSON."""


class _Retryable(Exception):
    """A failure that may go away on the next attempt (5xx, network, bad JSON)."""


def fetch_json(url: str, params: dict | None = None, timeout: float = DEFAULT_TIMEOUT) -> Any:
    """GET a URL and return the parsed JSON body."""
    if not url.startswith(("http://", "https://")):
        raise FetchError(f"Only http(s) URLs are allowed, got: {url!r}")

    last_error: Exception | None = None
    for attempt in range(1, RETRIES + 1):
        try:
            with requests.get(url, params=params, timeout=timeout, stream=True) as resp:
                if resp.status_code >= 500:
                    raise _Retryable(f"Server error {resp.status_code}")
                if resp.status_code != 200:
                    # 4xx will not fix itself, so do not retry.
                    raise FetchError(f"HTTP {resp.status_code} from {resp.url}")

                content_type = resp.headers.get("Content-Type", "")
                if "json" not in content_type:
                    raise FetchError(f"Expected JSON, got Content-Type {content_type!r}")

                body = bytearray()
                for chunk in resp.iter_content(chunk_size=65536):
                    body.extend(chunk)
                    if len(body) > MAX_BYTES:
                        raise FetchError(f"Response larger than {MAX_BYTES} bytes")
                return json.loads(body)
        except (_Retryable, requests.RequestException, json.JSONDecodeError) as exc:
            last_error = exc
        if attempt < RETRIES:
            time.sleep(0.5 * attempt)  # simple backoff

    raise FetchError(f"Failed after {RETRIES} attempts: {last_error}")
