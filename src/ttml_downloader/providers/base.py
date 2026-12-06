"""Base definitions for lyrics providers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Candidate:
    source: str
    track_name: str = ""
    artist_name: str = ""
    album_name: str = ""
    duration: int = 0
    isrc: str = ""
    timing_type: str = ""  # word / syllable / line / unknown
    content_url: str = ""
    extra: dict = field(default_factory=dict)

    def worded(self) -> bool:
        return self.timing_type in {"word", "syllable"}


@dataclass
class ProviderResult:
    source: str
    candidates: List[Candidate] = field(default_factory=list)
    error: Optional[str] = None
