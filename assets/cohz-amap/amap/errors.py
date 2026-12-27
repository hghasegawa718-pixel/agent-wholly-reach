"""Errors raised by the clients."""

from __future__ import annotations


class AmapError(RuntimeError):
    """Raised when a request fails or returns an unexpected response."""


class AmapBlockedError(AmapError):
    """Raised when every attempt was refused by RGV587 risk control."""
