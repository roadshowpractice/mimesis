"""Extract clean midpoint audio windows from timed segments.

This module implements the controlled sampling strategy:
for each timed utterance/segment, take a short window centered
on the temporal midpoint. This avoids edge artifacts and yields
more stable speaker embeddings.
"""

from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def extract_midpoint_clips(
    segments: list[dict[str, Any]],
    audio_path: str | Path,
    window_sec: float = 1.5,
    output_dir: str | Path | None = None,
    min_duration: float = 0.6,
    sample_rate: int = 16000,
) -> list[dict[str, Any]]:
    """
    For each segment, cut a clean window centered on its midpoint.

    Parameters
    ----------
    segments :
        List of dicts with at least "start" and "end" (seconds).
        Optional keys such as "source", "text", "speaker" are preserved.
    audio_path :
        Path to the source audio or video file.
    window_sec :
        Total length of the extracted midpoint window in seconds.
    output_dir :
        Directory in which to write the clip files.
        If None, a temporary directory is created.
    min_duration :
        Skip segments shorter than this (seconds).
    sample_rate :
        Target sample rate for the extracted clips (Hz).

    Returns
    -------
    list[dict]
        Each dict contains the original fields plus:
        - clip_path
        - original_start, original_end
        - midpoint
        - window_start, window_end
        - window_sec
    """
    audio_path = Path(audio_path)
    if not audio_path.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    if output_dir is None:
        output_dir = Path(tempfile.mkdtemp(prefix="mimesis_midpoints_"))
    else:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

    half = window_sec / 2.0
    results: list[dict[str, Any]] = []

    for i, seg in enumerate(segments):
        start = float(seg["start"])
        end = float(seg["end"])
        duration = end - start

        if duration < min_duration:
            logger.debug(
                "Skipping short segment %.2f–%.2f (%.2fs < %.2fs)",
                start, end, duration, min_duration,
            )
            continue

        midpoint = (start + end) / 2.0
        win_start = max(0.0, midpoint - half)
        win_end = win_start + window_sec

        # Keep original metadata and add window information
        clip_info = dict(seg)
        clip_info.update(
            {
                "original_start": start,
                "original_end": end,
                "midpoint": midpoint,
                "window_start": win_start,
                "window_end": win_end,
                "window_sec": window_sec,
            }
        )

        clip_name = f"midpoint_{i:04d}_{win_start:.2f}_{win_end:.2f}.wav"
        clip_path = output_dir / clip_name

        success = _extract_audio_window(
            audio_path=audio_path,
            start=win_start,
            duration=window_sec,
            output_path=clip_path,
            sample_rate=sample_rate,
        )

        if success:
            clip_info["clip_path"] = str(clip_path)
            results.append(clip_info)
        else:
            logger.warning("Failed to extract window for segment %d", i)

    logger.info(
        "Extracted %d midpoint clips from %d segments → %s",
        len(results), len(segments), output_dir,
    )
    return results


def _extract_audio_window(
    audio_path: Path,
    start: float,
    duration: float,
    output_path: Path,
    sample_rate: int = 16000,
) -> bool:
    """
    Use ffmpeg to extract a precise mono window.
    Returns True on success.
    """
    cmd = [
        "ffmpeg",
        "-y",
        "-ss", f"{start:.3f}",
        "-i", str(audio_path),
        "-t", f"{duration:.3f}",
        "-ac", "1",                  # mono
        "-ar", str(sample_rate),     # target sample rate
        "-acodec", "pcm_s16le",
        str(output_path),
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            logger.error("ffmpeg failed: %s", result.stderr.strip())
            return False
        return output_path.exists() and output_path.stat().st_size > 0
    except FileNotFoundError:
        logger.error("ffmpeg not found on PATH")
        return False
    except Exception as e:
        logger.error("Unexpected error during extraction: %s", e)
        return False
