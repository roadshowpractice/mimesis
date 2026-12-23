"""Optional full automatic diarization wrappers."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def run_full_diarization(
    audio_path: str | Path,
    backend: str = "pyannote",
    min_speakers: int | None = None,
    max_speakers: int | None = None,
) -> list[dict[str, Any]]:
    """
    Run a full speaker diarization pipeline.

    Returns
    -------
    list[dict]
        [{"start": float, "end": float, "speaker": str}, ...]
    """
    # TODO: wrap pyannote.audio or the lightweight 'diarize' package
    raise NotImplementedError("run_full_diarization is not yet implemented")
