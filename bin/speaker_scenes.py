#!/usr/bin/env python3
"""Cut a recording into speaker turns (two speakers) and report how separable they are.

Acoustic diarization only: numpy + ffmpeg, no torch, no Hugging Face token.
See lib/mimesis/speakers.py for the method. A/B labels are arbitrary.

  bin/speaker_scenes.py MEDIA [--out DIR] [--cut-dir DIR] [--k 2]

Writes to --out (default <media>_speakers):
  segments.tsv   start_s, end_s, speaker, windows
  speakers.json  counts, per-speaker pitch/energy, separation metrics
  report.md      the same as a plain report
  timeline.svg   speaker bands over time
--cut-dir also writes one audio clip (.m4a) per turn.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))

from mimesis.speakers import diarize  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Two-speaker acoustic diarization (numpy + ffmpeg).")
    ap.add_argument("input", help="audio or video file")
    ap.add_argument("--out", default=None, help="output dir (default: <media>_speakers)")
    ap.add_argument("--cut-dir", default=None, help="write one audio clip per turn here")
    ap.add_argument("--k", type=int, default=2, help="number of speakers to force (default 2)")
    a = ap.parse_args()

    out = a.out or (os.path.splitext(a.input)[0] + "_speakers")
    report = diarize(a.input, out, k=a.k, cut_dir=a.cut_dir)
    print(json.dumps(report["separation"], indent=2))
    print("speakers:", {k: v["speech_frac"] for k, v in report["speakers"].items()})
    print("out:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
