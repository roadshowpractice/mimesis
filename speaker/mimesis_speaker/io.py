"""I/O helpers for loading segments, SRTs, and scene breakdowns."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def load_segments_from_srt(srt_path: str | Path) -> list[dict[str, Any]]:
    """Load timed segments from an SRT file."""
    raise NotImplementedError("load_segments_from_srt is not yet implemented")


def load_segments_from_json(json_path: str | Path) -> list[dict[str, Any]]:
    """Load timed segments from a JSON scene-breakdown or sentence file."""
    raise NotImplementedError("load_segments_from_json is not yet implemented")
