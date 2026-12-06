"""HTTP downloading helpers with retry/backoff."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import requests


DEFAULT_TIMEOUT = 20
DEFAULT_UA = "ttml-downloader/1.0 (https://github.com/amll-dev/amll-ttml-db)"


def fetch_text(url: str, timeout: int = DEFAULT_TIMEOUT, retries: int = 3, ua: str = DEFAULT_UA) -> str:
    if not url.startswith("https://"):
        raise ValueError("Only https URLs are allowed")
    last_exc: Optional[Exception] = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, timeout=timeout, headers={"User-Agent": ua})
            if resp.status_code == 404:
                raise FileNotFoundError(f"404 {url}")
            resp.raise_for_status()
            if not resp.text:
                raise ValueError("Empty response")
            return resp.text
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Failed to fetch {url}: {last_exc}")


def save_text(path, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
