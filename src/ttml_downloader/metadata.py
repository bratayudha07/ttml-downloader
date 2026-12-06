"""Audio metadata reading using mutagen."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

SUPPORTED_EXTENSIONS = {".flac", ".mp3", ".m4a", ".aac", ".ogg", ".opus", ".wav"}


@dataclass
class TrackInfo:
    path: Path
    title: str = ""
    artist: str = ""
    album: str = ""
    album_artist: str = ""
    duration: float = 0.0
    isrc: str = ""

    @property
    def stem(self) -> str:
        return self.path.stem


def _get_tag(audio, *keys: str) -> str:
    """Return first non-empty tag value matching one of keys."""
    lowered = {k.lower() for k in keys}
    tags = getattr(audio, "tags", None)
    if not tags:
        return ""
    # EasyTag interface
    try:
        for k in tags.keys():
            if k.lower() in lowered:
                vals = tags.get(k)
                if isinstance(vals, (list, tuple)):
                    for v in vals:
                        if v:
                            return str(v).strip()
                elif vals:
                    return str(vals).strip()
    except Exception:
        pass
    # Fallback: dict-like
    for k in keys:
        try:
            v = tags.get(k)
        except Exception:
            v = None
        if v is None:
            continue
        if isinstance(v, (list, tuple)):
            for item in v:
                if item:
                    return str(item).strip()
        if v:
            return str(v).strip()
    return ""


def read_metadata(path: Path) -> TrackInfo:
    info = TrackInfo(path=path)
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        # still try
        pass
    try:
        import mutagen

        audio = mutagen.File(str(path), easy=True)
        if audio is not None:
            info.duration = float(getattr(audio.info, "length", 0.0) or 0.0)
            info.title = _get_tag(audio, "title", "tit2", "©nam")
            info.artist = _get_tag(audio, "artist", "tpe1", "©art")
            info.album = _get_tag(audio, "album", "talb", "©alb")
            info.album_artist = _get_tag(
                audio, "albumartist", "album artist", "tpe2", "aart"
            )
            info.isrc = _get_tag(audio, "isrc", "tsrc")
    except Exception:
        audio = None

    # Fallback to filename if metadata incomplete
    if not info.title:
        info.title = path.stem
    if not info.artist:
        # try parse "Artist - Title" style
        info.artist = ""
    return info


def normalize(text: str) -> str:
    if not text:
        return ""
    import re

    text = text.strip().lower()
    # remove common parenthetical extras? keep as separate? We'll strip punctuation
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text).strip()
    return text
