#!/usr/bin/env python3
"""Hey, this is Ziggy. Measure speaking pitch (F0) per machine voice profile.

Replicable helper, Justin's rule. Inputs are the already-made midpoint
clips + embeddings from the mimesis_speaker runs on Pearl (Xmojo control
xpcwX-84EP0 and Strange Act Dec 22 AgNd5Qb1noE). Clips are assigned to
voices by re-clustering the saved embeddings at th=0.55, exactly as the
scenes-by-voice / calibration runs did (sizes must reproduce:
Xmojo 343/266/87, Dec 22 328/124/6). Pitch is then measured from the
audio itself, independent of the embeddings.

F0 method (numpy + soundfile only, no librosa): each 3.0 s 16 kHz mono
midpoint clip is framed 40 ms / hop 10 ms. Per frame: RMS gate, then
normalized autocorrelation; the pitch lag is searched over 60-400 Hz.
A frame counts as voiced only if autocorrelation clarity >= 0.60.
Octave guard: take the smallest lag whose peak is >= 90% of the best
peak in range (prefers the fundamental over its subharmonic). Parabolic
interpolation around the peak refines the lag. Per clip we keep the
median voiced-frame F0; per voice we aggregate clip medians (equal
weight per clip) plus pooled voiced-frame fraction and spectral
centroid. Aggregates only in the JSON: no raw embeddings, no centroids.

Recognition/measurement only. No cloning, no generative model. The
Xmojo people are real humans, not to be harassed, no robot casting.
Speaking pitch does not determine singing fach (bass/baritone/tenor);
see the companion MD.

Reproduce on Pearl:
  cd ~/repos/mimesis_speaker
  .venv/bin/python measure_voice_pitch.py --out /tmp/voice_pitch.json
"""
import argparse, collections, json, math
from pathlib import Path

import numpy as np
import soundfile as sf
from sklearn.cluster import AgglomerativeClustering

OUT = Path.home() / "repos/dl_wm/outputs"
JOBS = {
    "xmojo_xpcwX-84EP0": ("mimesis_speaker_xpcwX-84EP0_2026-12-22",
                           ["Joe_present", "Derek_present", "Dan_excerpted"]),
    "strange_act_dec22_AgNd5Qb1noE": ("mimesis_speaker_AgNd5Qb1noE_2026-12-22",
                                       ["voice_01", "voice_02", "voice_03"]),
}
FMIN, FMAX = 60.0, 400.0
FRAME_MS, HOP_MS, CLARITY_MIN = 40.0, 10.0, 0.60


def labels_for(emb, names, th=0.55):
    lab = AgglomerativeClustering(n_clusters=None, distance_threshold=th,
                                  metric="cosine", linkage="average").fit_predict(emb)
    sizes = collections.Counter(lab)
    top = [c for c, _ in sizes.most_common(len(names))]
    name = {c: names[i] for i, c in enumerate(top)}
    return [name.get(l, "noise") for l in lab], sizes.most_common()


def frame_f0(frame, sr):
    """Return (f0_hz or None, clarity). Normalized autocorrelation."""
    frame = frame - frame.mean()
    energy = float(np.dot(frame, frame))
    if energy <= 0:
        return None, 0.0
    corr = np.correlate(frame, frame, mode="full")[len(frame) - 1:]
    corr = corr / energy
    lo = max(1, int(sr / FMAX))
    hi = min(len(corr) - 2, int(sr / FMIN))
    if hi <= lo:
        return None, 0.0
    seg = corr[lo:hi + 1]
    best = float(seg.max())
    if best < CLARITY_MIN:
        return None, best
    # octave guard: smallest local peak reaching 90% of best
    lag = lo + int(np.argmax(seg))
    for i in range(1, len(seg) - 1):
        if seg[i] >= 0.90 * best and seg[i] >= seg[i - 1] and seg[i] >= seg[i + 1]:
            lag = lo + i
            break
    # parabolic interpolation
    a, b, c = corr[lag - 1], corr[lag], corr[lag + 1]
    denom = a - 2 * b + c
    shift = 0.5 * (a - c) / denom if denom != 0 else 0.0
    return sr / (lag + shift), float(corr[lag])


def clip_pitch(path):
    x, sr = sf.read(path, always_2d=False)
    if x.ndim > 1:
        x = x.mean(axis=1)
    x = x.astype(np.float64)
    fl, hop = int(sr * FRAME_MS / 1000), int(sr * HOP_MS / 1000)
    # RMS gate relative to clip peak frame RMS
    starts = list(range(0, max(1, len(x) - fl + 1), hop))
    rms = np.array([np.sqrt(np.mean(x[s:s + fl] ** 2) + 1e-12) for s in starts])
    gate = 0.15 * rms.max() if len(rms) else 0
    f0s, centroids = [], []
    freqs = np.fft.rfftfreq(fl, 1 / sr)
    win = np.hanning(fl)
    for s, r in zip(starts, rms):
        if r < gate:
            continue
        frame = x[s:s + fl]
        f0, _ = frame_f0(frame * win, sr)
        if f0 and FMIN <= f0 <= FMAX:
            f0s.append(f0)
        mag = np.abs(np.fft.rfft(frame * win))
        if mag.sum() > 0:
            centroids.append(float((freqs * mag).sum() / mag.sum()))
    return {
        "f0_median": float(np.median(f0s)) if f0s else None,
        "n_voiced_frames": len(f0s),
        "n_frames_gated": int((rms >= gate).sum()) if len(rms) else 0,
        "centroid_median": float(np.median(centroids)) if centroids else None,
    }


def pct(vals, q):
    return round(float(np.percentile(vals, q)), 1) if len(vals) else None


def note_name(hz):
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    midi = 69 + 12 * math.log2(hz / 440.0)
    m = int(round(midi))
    return f"{names[m % 12]}{m // 12 - 1}"


def aggregate(rows):
    med = [r["f0_median"] for r in rows if r["f0_median"]]
    cen = [r["centroid_median"] for r in rows if r["centroid_median"]]
    vf = sum(r["n_voiced_frames"] for r in rows)
    gf = sum(r["n_frames_gated"] for r in rows)
    out = {
        "n_clips": len(rows),
        "n_clips_with_pitch": len(med),
        "f0_median_hz": pct(med, 50),
        "f0_mean_hz": round(float(np.mean(med)), 1) if med else None,
        "f0_p10_hz": pct(med, 10), "f0_p25_hz": pct(med, 25),
        "f0_p75_hz": pct(med, 75), "f0_p90_hz": pct(med, 90),
        "voiced_frame_fraction": round(vf / gf, 3) if gf else None,
        "spectral_centroid_median_hz": pct(cen, 50),
    }
    if med:
        out["f0_median_note"] = note_name(out["f0_median_hz"])
        out["iqr_semitones"] = round(12 * math.log2(out["f0_p75_hz"] / out["f0_p25_hz"]), 2)
        out["p10_p90_semitones"] = round(12 * math.log2(out["f0_p90_hz"] / out["f0_p10_hz"]), 2)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/voice_pitch.json")
    args = ap.parse_args()
    results = {}
    for job, (folder, names) in JOBS.items():
        p = OUT / folder
        emb = np.load(p / "embeddings.npy")
        clips = json.loads((p / "clips.json").read_text())
        voice, sizes = labels_for(emb, names)
        per = collections.defaultdict(list)
        for meta, v in zip(clips, voice):
            if v == "noise":
                continue
            per[v].append(clip_pitch(meta["clip_path"]))
        results[job] = {
            "folder": folder,
            "cluster_sizes_top": [[int(c), int(n)] for c, n in sizes[:6]],
            "voices": {v: aggregate(per[v]) for v in names},
        }
        print(job, json.dumps(results[job], indent=1))
    Path(args.out).write_text(json.dumps(results, indent=1))
    print("wrote", args.out)


if __name__ == "__main__":
    main()
