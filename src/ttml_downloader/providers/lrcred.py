"""lrc.red lyrics provider (formerly Binimum)."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

import requests

from .base import Candidate, ProviderResult
from ..useragent import user_agent

SEARCH_URL = "https://lrc.red/api/v1"


def _retry_delay(response: requests.Response, attempt: int) -> float:
    raw = response.headers.get("Retry-After", "").strip()
    if raw:
        try:
            return max(0.0, min(60.0, float(raw)))
        except ValueError:
            pass
    return float(2**attempt)


class LrcRedProvider:
    """Search lrc.red for word-level Apple Music style TTML sheets."""

    name = "lrc.red"

    def __init__(self, session: Optional[requests.Session] = None):
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "User-Agent": user_agent(),
                "Accept": "application/json",
            }
        )

    def _search(self, params: Dict[str, Any], timeout: int, retries: int) -> List[Dict[str, Any]]:
        last_exc: Optional[Exception] = None
        for attempt in range(retries):
            try:
                response = self.session.get(SEARCH_URL, params=params, timeout=timeout)
                if response.status_code == 404:
                    return []
                if response.status_code == 429:
                    last_exc = RuntimeError("lrc.red rate limit reached")
                    if attempt < retries - 1:
                        time.sleep(_retry_delay(response, attempt))
                    continue
                response.raise_for_status()
                content_type = response.headers.get("Content-Type", "")
                if "json" not in content_type.lower():
                    raise RuntimeError(
                        "lrc.red returned HTML instead of JSON; check the User-Agent contact"
                    )
                data = response.json()
                if not isinstance(data, dict):
                    return []
                results = data.get("results", [])
                return results if isinstance(results, list) else []
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < retries - 1:
                    time.sleep(2**attempt)
        raise RuntimeError(f"lrc.red request failed: {last_exc}")

    def _candidate(self, item: Dict[str, Any]) -> Optional[Candidate]:
        url = item.get("lyricsUrl") or item.get("lyrics_url")
        if not url:
            return None
        try:
            duration = int(item.get("duration", 0) or 0)
        except (TypeError, ValueError):
            duration = 0
        return Candidate(
            source="lrc.red",
            track_name=str(item.get("track_name", "") or item.get("trackName", "")),
            artist_name=str(item.get("artist_name", "") or item.get("artistName", "")),
            album_name=str(item.get("album_name", "") or item.get("albumName", "")),
            duration=duration,
            isrc=str(item.get("isrc", "") or item.get("id", "")),
            timing_type=str(item.get("timing_type", "") or item.get("timingType", "")),
            content_url=url,
            extra={"raw": item},
        )

    def search(self, track, timeout: int = 20, retries: int = 3) -> ProviderResult:
        result = ProviderResult(source="lrc.red")
        title = (track.title or "").strip()
        artist = (track.artist or "").strip()
        if not title:
            result.error = "track has no title"
            return result

        try:
            items: List[Dict[str, Any]] = []

            # An ISRC identifies the exact recording, so try it before any fuzzy
            # title/artist search when the audio file carries one.
            isrc = (track.isrc or "").strip().upper()
            if isrc:
                items = self._search({"isrc": isrc}, timeout, retries)

            if not items:
                params: Dict[str, Any] = {"track": title}
                if artist:
                    params["artist"] = artist
                if track.duration and track.duration > 0:
                    params["duration"] = str(int(track.duration))

                if track.album:
                    params["album"] = track.album

                items = self._search(params, timeout, retries)

                # lrc.red may name an album edition differently. Retry without
                # the album rather than reporting a miss.
                if not items and track.album:
                    params.pop("album", None)
                    items = self._search(params, timeout, retries)
        except Exception as exc:  # noqa: BLE001
            result.error = str(exc)
            return result

        for item in items:
            if not isinstance(item, dict):
                continue
            candidate = self._candidate(item)
            if candidate is not None:
                result.candidates.append(candidate)
        return result
