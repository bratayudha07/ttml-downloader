"""Identity sent to lyrics services that require it."""

from __future__ import annotations

import os

from . import __version__

# lrc.red requires a User-Agent that names the app, with a link and a contact
# email. Keep the default here and let users override it without editing code.
DEFAULT_CONTACT = (
    "https://github.com/bratayudha07/ttml-downloader; "
    "robbihamdi@mail.uinssc.ac.id"
)


def user_agent() -> str:
    """Return the User-Agent this tool identifies itself with."""
    contact = os.environ.get("TTML_DOWNLOADER_CONTACT", DEFAULT_CONTACT).strip()
    return f"ttml-downloader/{__version__} (+{contact})"
