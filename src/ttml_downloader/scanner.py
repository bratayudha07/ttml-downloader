"""Scan directories for audio files."""

from __future__ import annotations

from pathlib import Path
from typing import List

from .metadata import SUPPORTED_EXTENSIONS


def scan_music(root: Path) -> List[Path]:
    root = Path(root).expanduser().resolve()
    results: List[Path] = []
    if not root.exists():
        return results
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS:
            results.append(p)
    results.sort()
    return results
