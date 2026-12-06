"""Lyrics providers."""

from .base import Candidate, ProviderResult  # noqa: F401
from .lrcred import LrcRedProvider  # noqa: F401

__all__ = ["Candidate", "LrcRedProvider", "ProviderResult"]
