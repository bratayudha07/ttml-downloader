"""HTTP downloading helpers with retry/backoff."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import requests

from .useragent import user_agent

DEFAULT_TIMEOUT = 20


def _retry_delay(response: requests.Response, attempt: int) -> float:
    """Respect Retry-After when present, otherwise back off exponentially."""
    raw = response.headers.get("Retry-After", "").strip()
    if raw:
        try:
            return max(0.0, min(60.0, float(raw)))
        except ValueError:
            pass
    return float(2**attempt)


def fetch_text(
    url: str,
    timeout: int = DEFAULT_TIMEOUT,
    retries: int = 3,
    ua: Optional[str] = None,
) -> str:
    if not url.startswith("https://"):
        raise ValueError("Only https URLs are allowed")
    last_exc: Optional[Exception] = None
    headers = {"User-Agent": ua or user_agent()}
    for attempt in range(retries):
        try:
            resp = requests.get(url, timeout=timeout, headers=headers)
            if resp.status_code == 404:
                raise FileNotFoundError(f"404 {url}")
            if resp.status_code == 429:
                last_exc = RuntimeError(f"429 rate limited: {url}")
                if attempt < retries - 1:
                    time.sleep(_retry_delay(resp, attempt))
                continue
            resp.raise_for_status()
            if not resp.text:
                raise ValueError("Empty response")
            return resp.text
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if attempt < retries - 1:
                time.sleep(2**attempt)
    raise RuntimeError(f"Failed to fetch {url}: {last_exc}")


def save_text(path, text: str) -> None:
    """Write text atomically so a partial download never becomes the sidecar."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    temporary = p.with_name(p.name + ".part")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(p)
