"""AMLL TTML Database provider (indexed local copy)."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from .base import Candidate, ProviderResult
from ..metadata import normalize

INDEX_URL = "https://raw.githubusercontent.com/amll-dev/amll-ttml-db/main/metadata/raw-lyrics-index.jsonl"
RAW_BASE = "https://raw.githubusercontent.com/amll-dev/amll-ttml-db/main/raw-lyrics/"
DEFAULT_UA = "ttml-downloader/1.0"
INDEX_MAX_AGE = 7 * 24 * 3600


def _metadata_to_dict(meta_list: List) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    for item in meta_list or []:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            continue
        key = str(item[0])
        vals = item[1]
        if not isinstance(vals, (list, tuple)):
            vals = [vals]
        out[key] = [str(v) for v in vals]
    return out


class AMLLProvider:
    name = "AMLL"

    def __init__(self, cache_dir: Optional[Path] = None):
        self.cache_dir = cache_dir or (Path.home() / ".cache" / "ttml-downloader")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.cache_dir / "amll_raw_lyrics_index.jsonl"
        self._entries: Optional[List[Dict[str, Any]]] = None
        self._title_index: Optional[Dict[str, List[Dict[str, Any]]]] = None

    def _index_stale(self) -> bool:
        if not self.index_path.exists():
            return True
        age = time.time() - self.index_path.stat().st_mtime
        return age > INDEX_MAX_AGE

    def _download_index(self, timeout: int) -> None:
        resp = requests.get(INDEX_URL, timeout=timeout, headers={"User-Agent": DEFAULT_UA})
        resp.raise_for_status()
        self.index_path.write_text(resp.text, encoding="utf-8")

    def _load_index(self, timeout: int, retries: int) -> None:
        if self._entries is not None:
            return
        if self._index_stale():
            last = None
            for attempt in range(retries):
                try:
                    self._download_index(timeout)
                    break
                except Exception as exc:  # noqa: BLE001
                    last = exc
                    if attempt < retries - 1:
                        time.sleep(2 ** attempt)
            else:
                # If download failed but cache exists, use stale cache
                if not self.index_path.exists():
                    raise RuntimeError(f"Cannot download AMLL index: {last}")
        entries: List[Dict[str, Any]] = []
        with self.index_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                meta = _metadata_to_dict(obj.get("metadata", []))
                entries.append(
                    {
                        "metadata": meta,
                        "rawLyricFile": obj.get("rawLyricFile", ""),
                        "musicName": meta.get("musicName", []),
                        "artists": meta.get("artists", []),
                        "album": meta.get("album", []),
                    }
                )
        self._entries = entries
        # title index
        idx: Dict[str, List[Dict[str, Any]]] = {}
        for e in entries:
            for t in e["musicName"]:
                key = normalize(t)
                if key:
                    idx.setdefault(key, []).append(e)
        self._title_index = idx

    def search(self, track, timeout: int = 20, retries: int = 3) -> ProviderResult:
        pr = ProviderResult(source="AMLL TTML Database")
        try:
            self._load_index(timeout, retries)
        except Exception as exc:  # noqa: BLE001
            pr.error = f"index unavailable: {exc}"
            return pr

        assert self._entries is not None and self._title_index is not None

        track_title_norm = normalize(track.title)
        # exact title matches
        matched_entries: List[Dict[str, Any]] = []
        if track_title_norm and track_title_norm in self._title_index:
            matched_entries = list(self._title_index[track_title_norm])
        # Fallback fuzzy if none
        if not matched_entries:
            for key, entries in self._title_index.items():
                from ..metadata import normalize as _n

                # token overlap
                t1 = set(track_title_norm.split())
                t2 = set(key.split())
                if not t1 or not t2:
                    continue
                inter = len(t1 & t2)
                union = len(t1 | t2)
                if union and inter / union >= 0.6:
                    matched_entries.extend(entries)
            # dedup by rawLyricFile
            seen = set()
            uniq = []
            for e in matched_entries:
                if e["rawLyricFile"] in seen:
                    continue
                seen.add(e["rawLyricFile"])
                uniq.append(e)
            matched_entries = uniq

        for e in matched_entries:
            titles = e["musicName"] or [""]
            artists = e["artists"] or [""]
            albums = e["album"] or [""]
            raw_file = e["rawLyricFile"]
            if not raw_file:
                continue
            url = RAW_BASE + raw_file
            pr.candidates.append(
                Candidate(
                    source="AMLL TTML Database",
                    track_name=titles[0] if titles else "",
                    artist_name=", ".join(artists),
                    album_name=albums[0] if albums else "",
                    duration=0,
                    timing_type="word",
                    content_url=url,
                    extra={"all_artists": artists, "all_albums": albums},
                )
            )
        return pr
