#!/usr/bin/env python3
"""voice_range.py — F0/centroid/energy stats for named time ranges of one audio file.

Used by t/50-voice-range.t. Dependency-light by design: numpy + ffmpeg only
(no scipy, no model), so it runs in the mimesis venv.

Usage:
  voice_range.py --audio FILE --range host_intro=94.2:375.6 \
      --range host_preamble=56.6:94.2 --range prayer=0:54.4 --range guest=375.6:600

Prints JSON: {ranges: {name: {speech_s, f0:{...}, centroid_hz, rms}}}
"""
import argparse
import json
import math
import subprocess
import sys

import numpy as np

SR = 16000
FRAME = 400      # 25 ms
HOP = 160        # 10 ms
NFFT = 512
EPS = 1e-10


def decode_audio(path, max_seconds=0):
    cmd = ["ffmpeg", "-v", "error"]
    if max_seconds:
        cmd += ["-t", str(max_seconds)]
    cmd += ["-i", str(path), "-vn", "-ac", "1", "-ar", str(SR),
            "-f", "s16le", "-acodec", "pcm_s16le", "-"]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0:
        sys.exit("ffmpeg failed: " + p.stderr.decode(errors="replace")[-500:])
    return np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def frames_and_stats(x):
    x = np.append(x[0], x[1:] - 0.97 * x[:-1]).astype(np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(x, FRAME)[::HOP]
    n = len(frames)
    win = np.hamming(FRAME).astype(np.float32)
    freqs = np.fft.rfftfreq(NFFT, 1.0 / SR).astype(np.float32)
    rms = np.empty(n, dtype=np.float32)
    centroid = np.empty(n, dtype=np.float32)
    step = 20000
    for s in range(0, n, step):
        f = frames[s:s + step].astype(np.float32) * win
        rms[s:s + step] = np.sqrt(np.mean(f ** 2, axis=1) + EPS)
        spec = np.abs(np.fft.rfft(f, NFFT)) ** 2
        centroid[s:s + step] = ((spec @ freqs) / (np.sum(spec, axis=1) + EPS)).astype(np.float32)
    return frames, rms, centroid, n


def f0_stats(frames, idx):
    if len(idx) == 0:
        return None
    idx = idx[:3000]
    f = frames[idx].astype(np.float32)
    f = f - f.mean(axis=1, keepdims=True)
    f = f * np.hamming(FRAME).astype(np.float32)
    spec = np.fft.rfft(f, 1024)
    ac = np.fft.irfft(spec * np.conj(spec), 1024)[:, :201]
    ac = ac / (ac[:, :1] + EPS)
    min_lag, max_lag = int(SR / 400), int(SR / 80)
    seg = ac[:, min_lag:max_lag + 1]
    lag = np.argmax(seg, axis=1) + min_lag
    strength = seg[np.arange(len(seg)), lag - min_lag]
    ok = strength > 0.3
    if not np.any(ok):
        return None
    f0 = SR / lag[ok]
    return {"median_hz": round(float(np.median(f0)), 1),
            "p10_hz": round(float(np.percentile(f0, 10)), 1),
            "p90_hz": round(float(np.percentile(f0, 90)), 1),
            "voiced_frames": int(np.sum(ok))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True)
    ap.add_argument("--range", action="append", required=True,
                    metavar="NAME=START:END")
    a = ap.parse_args()

    ranges = []
    for spec in a.range:
        name, span = spec.split("=", 1)
        s, e = span.split(":", 1)
        ranges.append((name, float(s), float(e)))
    x = decode_audio(a.audio, max_seconds=max(e for _, _, e in ranges))
    frames, rms, centroid, n = frames_and_stats(x)
    noise = float(np.percentile(rms, 20))
    peak = float(np.percentile(rms, 95))
    speech = rms > max(noise * 1.5, peak * 0.08)

    out = {}
    for name, s, e in ranges:
        lo, hi = int(s * SR / HOP), min(n, int(e * SR / HOP))
        sp = np.arange(lo, hi)[speech[lo:hi]]
        out[name] = {
            "range_s": [s, e],
            "speech_s": round(len(sp) * HOP / SR, 2),
            "f0": f0_stats(frames, sp),
            "centroid_hz": round(float(np.median(centroid[sp])), 1) if len(sp) else None,
            "rms": round(float(np.mean(rms[sp])), 4) if len(sp) else None,
        }
    print(json.dumps({"audio": a.audio, "ranges": out}, indent=1))


if __name__ == "__main__":
    main()
