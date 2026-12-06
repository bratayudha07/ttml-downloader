"""Validate downloaded TTML content."""

from __future__ import annotations

import re
from xml.etree import ElementTree as ET


def is_valid_ttml(text: str) -> bool:
    if not text or not text.strip():
        return False
    s = text.strip()
    if "<" not in s or ">" not in s:
        return False
    try:
        root = ET.fromstring(s)
    except ET.ParseError:
        return False
    tag = root.tag.split("}")[-1].lower()
    if tag != "tt":
        return False
    # must contain at least one text/timing element-ish
    if "ttml" not in s.lower() and "xmlns" not in s.lower():
        pass
    # ensure <p> or <span> present (lyrics)
    if "<p" not in s.lower() and "<span" not in s.lower():
        return False
    return True


def sanitize_filename(name: str) -> str:
    # remove path traversal
    name = name.replace("..", "")
    name = re.sub(r"[\\/:*?\"<>|]", "_", name)
    return name.strip()
