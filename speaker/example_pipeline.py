#!/usr/bin/env python3
"""Minimal example of the mimesis_speaker pipeline.

This script demonstrates the intended end-to-end flow:
  segments → midpoint clips → embeddings → speaker inventory
"""

from __future__ import annotations

import json
from pathlib import Path

from mimesis_speaker import (
    extract_midpoint_clips,
    compute_embeddings,
    build_speaker_inventory,
)


def main():
    # ------------------------------------------------------------------
    # 1. Load or define timed segments
    #    (In practice these come from an SRT, scene breakdown, or Whisper)
    # ------------------------------------------------------------------
    segments = [
        {"start": 12.4, "end": 18.1, "source": "interview_a.wav", "text": "..."},
        {"start": 19.0, "end": 25.7, "source": "interview_a.wav", "text": "..."},
        # ... more segments
    ]

    audio_path = Path("path/to/interview_a.wav")

    # ------------------------------------------------------------------
    # 2. Extract clean midpoint windows
    # ------------------------------------------------------------------
    clips = extract_midpoint_clips(
        segments=segments,
        audio_path=audio_path,
        window_sec=1.5,
        output_dir="midpoint_clips",
    )
    print(f"Extracted {len(clips)} midpoint clips")

    # ------------------------------------------------------------------
    # 3. Compute speaker embeddings
    # ------------------------------------------------------------------
    embedded = compute_embeddings(
        clips,
        model_name="wespeaker-resnet34",
        device="cpu",
    )
    print(f"Computed embeddings for {len(embedded)} clips")

    # ------------------------------------------------------------------
    # 4. Build speaker inventory
    # ------------------------------------------------------------------
    inventory = build_speaker_inventory(
        embedded,
        distance_threshold=0.40,
    )
    print(f"Found {inventory['n_speakers']} speakers")

    # Optional: save inventory summary
    summary = {
        "n_speakers": inventory["n_speakers"],
        "speakers": {
            spk: {
                "n_clips": info["n_clips"],
                "sources": list(info["sources"]),
            }
            for spk, info in inventory["speakers"].items()
        },
    }
    Path("inventory_summary.json").write_text(json.dumps(summary, indent=2))
    print("Wrote inventory_summary.json")


if __name__ == "__main__":
    main()
