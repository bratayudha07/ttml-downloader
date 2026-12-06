"""Validate downloaded TTML content and inspect its timing level."""

from __future__ import annotations

import re
from typing import Optional
from xml.etree import ElementTree as ET

TimingKind = str  # "word" | "line" | "plain" | "invalid"


def _root(text: str) -> Optional[ET.Element]:
    """Parse a TTML document, returning ``None`` when it is not valid XML."""
    if not text:
        return None
    cleaned = text.lstrip("\ufeff").strip()
    if "<" not in cleaned or ">" not in cleaned:
        return None
    try:
        return ET.fromstring(cleaned)
    except ET.ParseError:
        return None


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def timing_kind(text: str) -> TimingKind:
    """Return how a TTML document is timed.

    ``word`` means at least one timed ``<span>`` exists, which is what karaoke
    players use to highlight individual words. ``line`` means only paragraphs
    are timed, and ``plain`` means there is no timing at all.
    """
    root = _root(text)
    if root is None or _local_name(root.tag) != "tt":
        return "invalid"

    paragraphs = [el for el in root.iter() if _local_name(el.tag) == "p"]
    spans = [el for el in root.iter() if _local_name(el.tag) == "span"]
    if not paragraphs and not spans:
        return "invalid"

    for paragraph in paragraphs:
        for element in paragraph.iter():
            if _local_name(element.tag) == "span" and element.get("begin"):
                return "word"

    if any(paragraph.get("begin") for paragraph in paragraphs):
        return "line"
    return "plain"


def has_word_timing(text: str) -> bool:
    """Whether a TTML document times individual words."""
    return timing_kind(text) == "word"


def is_valid_ttml(text: str, require_word: bool = False) -> bool:
    """Validate a TTML document.

    With ``require_word`` the document must also contain timed word spans, so a
    line-synced file is rejected instead of silently replacing better lyrics.
    """
    kind = timing_kind(text)
    if kind == "invalid":
        return False
    if require_word:
        return kind == "word"
    return True


def sanitize_filename(name: str) -> str:
    # remove path traversal
    name = name.replace("..", "")
    name = re.sub(r"[\\/:*?\"<>|]", "_", name)
    return name.strip()
