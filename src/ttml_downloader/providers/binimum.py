"""Binimum (Apple Music lyrics) provider."""

from __future__ import annotations

import time
from typing import Any, Dict, List

import requests

from .base import Candidate, ProviderResult

ENDPOINT = "https://lyrics-api.binimum.org/"
DEFAULT_UA = "ttml-downloader/1.0 (https://github.com/sonorahq/sonora)"


class BinimumProvider:
    name = "Binimum"

    def search(self, track, timeout: int = 20, retries: int = 3) -> ProviderResult:
        pr = ProviderResult(source="Apple Music (Binimum)")
        params: Dict[str, Any] = {
            "track": track.title,
            "artist": track.artist,
        }
        if track.album:
            params["album"] = track.album
        if track.duration and track.duration > 0:
            params["duration"] = str(int(track.duration))
        last_exc = None
        for attempt in range(retries):
            try:
                resp = requests.get(
                    ENDPOINT,
                    params=params,
                    timeout=timeout,
                    headers={"User-Agent": DEFAULT_UA},
                )
                if resp.status_code == 404:
                    return pr  # no results
                resp.raise_for_status()
                data = resp.json()
                break
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)
        else:
            pr.error = f"request failed: {last_exc}"
            return pr

        for item in data.get("results", []) if isinstance(data, dict) else []:
            url = item.get("lyricsUrl") or item.get("lyrics_url")
            if not url:
                continue
            pr.candidates.append(
                Candidate(
                    source="Apple Music (Binimum)",
                    track_name=item.get("track_name", "") or item.get("trackName", ""),
                    artist_name=item.get("artist_name", "") or item.get("artistName", ""),
                    album_name=item.get("album_name", "") or item.get("albumName", ""),
                    duration=int(item.get("duration", 0) or 0),
                    timing_type=item.get("timing_type", "") or item.get("timingType", ""),
                    content_url=url,
                )
            )
        return pr
