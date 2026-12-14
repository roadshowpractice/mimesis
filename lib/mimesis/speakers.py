"""Speaker scenes: split a recording into turns of (up to) two speakers and
measure how separable they are, using only numpy + ffmpeg.

This is deliberately dependency-light so it runs on a 3.2 GB box without torch,
a Hugging Face token, or a pretrained diarizer. It is an *acoustic* diarizer:

  audio   ffmpeg -> mono 16 kHz float
  frames  25 ms window, 10 ms hop: log energy, zero-crossing rate, 13 MFCCs,
          autocorrelation F0
  speech  Otsu threshold on log energy, smoothed; run/gap cleanup
  windows 1.5 s with 0.75 s hop, kept when >=70% speech
  features mean MFCC c1..c12, MFCC spread, pitch median, voiced fraction,
          log energy, ZCR
  clusters k-means (k=2, k-means++, fixed seed), labels smoothed and short
          turns merged
  output  segments TSV, speakers JSON, timeline SVG, report.md, optional audio
          clips per turn

The "digital proof" is the separation report in speakers.json/report.md:
silhouette, between/within centroid distance, a Fisher ratio, per-speaker pitch
and energy with a permutation p-value, and the balance of speech time. It says
whether the audio really splits into two stable voice clusters; it does not
claim which cluster is which person.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone

import numpy as np

SR = 16000
WIN = 400          # 25 ms
HOP = 160          # 10 ms
NFFT = 512
NMEL = 26
NCEP = 13
SEED = 0


# ---------------------------------------------------------------- audio / frames
def decode_audio(path: str, sr: int = SR) -> np.ndarray:
    """Decode the first audio stream to mono float32 at `sr` (ffmpeg)."""
    p = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1",
         "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True,
    )
    if p.returncode != 0:
        raise RuntimeError("ffmpeg could not decode %s: %s" % (path, p.stderr.decode("utf-8", "replace")[-500:]))
    x = np.frombuffer(p.stdout, dtype="<f4").astype(np.float32)
    if x.size < sr // 2:
        raise RuntimeError("audio too short (%d samples)" % x.size)
    return x


def frames(x: np.ndarray, win: int = WIN, hop: int = HOP) -> np.ndarray:
    n = 1 + (len(x) - win) // hop
    if n <= 0:
        raise RuntimeError("signal shorter than one frame")
    return np.lib.stride_tricks.sliding_window_view(x, win)[::hop][:n]


def log_energy(fr: np.ndarray) -> np.ndarray:
    return np.log(np.mean(fr * fr, axis=1) + 1e-12)


def zcr(fr: np.ndarray) -> np.ndarray:
    return np.mean(np.abs(np.diff(np.signbit(fr).astype(np.int8), axis=1)), axis=1)


def _mel(f):
    return 2595.0 * np.log10(1.0 + f / 700.0)


def _mel_inv(m):
    return 700.0 * (10.0 ** (m / 2595.0) - 1.0)


def mel_bank(nmel: int = NMEL, nfft: int = NFFT, sr: int = SR) -> np.ndarray:
    lo, hi = _mel(50.0), _mel(sr / 2)
    pts = _mel_inv(np.linspace(lo, hi, nmel + 2))
    bins = np.floor((nfft + 1) * pts / sr).astype(int)
    bank = np.zeros((nmel, nfft // 2 + 1))
    for i in range(nmel):
        a, b, c = bins[i], bins[i + 1], bins[i + 2]
        if b == a:
            b = a + 1
        if c == b:
            c = b + 1
        for k in range(a, b):
            bank[i, k] = (k - a) / max(1, b - a)
        for k in range(b, c):
            bank[i, k] = (c - k) / max(1, c - b)
    return bank


_DCT = np.cos(np.pi / NMEL * np.outer(np.arange(NCEP), np.arange(NMEL) + 0.5))


def mfcc(fr: np.ndarray, sr: int = SR) -> np.ndarray:
    pre = np.append(fr[:, :1], fr[:, 1:] - 0.97 * fr[:, :-1], axis=1)
    spec = np.abs(np.fft.rfft(pre * np.hamming(fr.shape[1]), n=NFFT)) ** 2
    mel = np.log(spec @ mel_bank().T + 1e-10)
    return mel @ _DCT.T


def f0_track(fr: np.ndarray, sr: int = SR) -> np.ndarray:
    """Autocorrelation F0 (Hz), NaN where unvoiced."""
    f = fr - fr.mean(axis=1, keepdims=True)
    spec = np.fft.rfft(f, n=2 * fr.shape[1])
    ac = np.fft.irfft(spec * np.conj(spec), axis=1)[:, :fr.shape[1]]
    lo, hi = int(sr / 320), int(sr / 70)
    seg = ac[:, lo:hi]
    lag = np.argmax(seg, axis=1) + lo
    peak = seg[np.arange(len(seg)), lag - lo]
    r0 = ac[:, 0] + 1e-12
    ratio = peak / r0
    out = np.full(len(fr), np.nan, dtype=np.float32)
    ok = ratio > 0.30
    out[ok] = sr / lag[ok]
    return out


def _otsu(v: np.ndarray, bins: int = 128) -> float:
    hist, edges = np.histogram(v, bins=bins)
    centers = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(hist)
    w1 = w0[-1] - w0
    m0 = np.cumsum(hist * centers)
    total = m0[-1]
    valid = (w0 > 0) & (w1 > 0)
    if not np.any(valid):
        return float(np.median(v))
    between = np.zeros(bins)
    between[valid] = (total * w0[valid] - m0[valid] * w0[-1]) ** 2 / (w0[valid] * w1[valid] + 1e-12)
    return float(centers[int(np.argmax(between))])


def speech_mask(energy: np.ndarray, zcr_v: np.ndarray, sr: int = SR) -> np.ndarray:
    """Hysteresis on log energy relative to the recording's noise floor.

    A single Otsu threshold sits too high on continuous interview audio (it
    keeps only the loudest fifth). This uses the 10th/90th percentiles as floor
    and speech level, with separate on/off thresholds, then cleans runs.
    """
    floor, top = np.percentile(energy, 10), np.percentile(energy, 90)
    hi, lo = floor + 0.40 * (top - floor), floor + 0.20 * (top - floor)
    mask = np.zeros(len(energy), dtype=bool)
    on = False
    for i, e in enumerate(energy):
        if e >= hi:
            on = True
        elif e <= lo:
            on = False
        mask[i] = on
    mask &= zcr_v < 0.50
    # median smoothing over ~50 ms, then drop short runs / fill short gaps
    def _median(m, k):
        pad = k // 2
        p = np.pad(m.astype(np.int8), pad, mode="edge")
        return np.array([np.median(p[i:i + k]) > 0 for i in range(len(m))], dtype=bool)
    mask = _median(mask, 5)
    min_run = int(0.20 * sr / HOP)
    min_gap = int(0.20 * sr / HOP)
    mask = _runs(mask, min_run, True)
    mask = _runs(mask, min_gap, False)
    return mask


def _runs(mask: np.ndarray, min_len: int, value: bool) -> np.ndarray:
    out = mask.copy()
    i, n = 0, len(mask)
    while i < n:
        j = i
        while j < n and mask[j] == mask[i]:
            j += 1
        if mask[i] == value and (j - i) < min_len:
            out[i:j] = not value
        i = j
    return out


# ---------------------------------------------------------------- windows/features
@dataclass
class Window:
    start: float
    end: float
    feats: np.ndarray


def make_windows(x, mf, pitch, energy, zm, mask) -> list[Window]:
    wlen = int(1.2 * SR / HOP)
    whop = int(0.6 * SR / HOP)
    out = []
    for s in range(0, len(mask) - wlen + 1, whop):
        sl = slice(s, s + wlen)
        if mask[sl].mean() < 0.50:
            continue
        m = mf[sl, 1:NCEP]
        p = pitch[sl]
        voiced = p[~np.isnan(p)]
        feats = np.concatenate([
            m.mean(axis=0),                 # 12 cepstra
            m.std(axis=0).mean(keepdims=True),
            [np.median(voiced) if voiced.size >= 3 else np.nan],
            [voiced.size / wlen],
            [energy[sl].mean()],
            [zm[sl].mean()],
        ])
        out.append(Window(s * HOP / SR, (s + wlen) * HOP / SR, feats))
    return out


def _fill_nan(F: np.ndarray) -> np.ndarray:
    F = F.copy()
    for c in range(F.shape[1]):
        col = F[:, c]
        bad = ~np.isfinite(col)
        if bad.all():
            col[:] = 0.0
        elif bad.any():
            col[bad] = np.median(col[~bad])
    return F


def kmeans2(F: np.ndarray, k: int = 2, restarts: int = 25):
    rng = np.random.default_rng(SEED)
    best = None
    n = len(F)
    for _ in range(restarts):
        # k-means++ init
        centers = [F[rng.integers(n)]]
        for _ in range(1, k):
            d = np.min([np.sum((F - c) ** 2, axis=1) for c in centers], axis=0)
            p = d / (d.sum() + 1e-12)
            centers.append(F[rng.choice(n, p=p)])
        C = np.array(centers)
        for _ in range(200):
            d = ((F[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
            lab = d.argmin(axis=1)
            newC = np.array([F[lab == j].mean(axis=0) if np.any(lab == j) else C[j] for j in range(k)])
            if np.allclose(newC, C):
                break
            C = newC
        d = ((F[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
        inertia = d.min(axis=1).sum()
        if best is None or inertia < best[0]:
            best = (inertia, lab.copy(), C.copy())
    return best[1], best[2]


def smooth_labels(lab: np.ndarray, min_run: int = 2, k: int = 2) -> np.ndarray:
    lab = lab.copy()
    # median-style: label wins if >= 2 of 3 neighbours agree
    for _ in range(2):
        for i in range(1, len(lab) - 1):
            lab[i] = np.median(lab[i - 1:i + 2])
    # merge runs shorter than min_run into the longer neighbour
    i = 0
    while i < len(lab):
        j = i
        while j < len(lab) and lab[j] == lab[i]:
            j += 1
        if (j - i) < min_run:
            left = lab[i - 1] if i > 0 else None
            right = lab[j] if j < len(lab) else None
            fill = left if left is not None else right
            lab[i:j] = fill
        i = j
    return lab


def silhouette(F: np.ndarray, lab: np.ndarray, max_points: int = 2000) -> float:
    """Mean silhouette over the points, subsampled to at most max_points.

    The exact metric is O(n^2 * dim); a long recording yields >10k windows and
    the full pairwise array is tens of GiB. An even subsample keeps the estimate
    stable and bounded (silhouette is a summary, not a per-point result).
    """
    F = np.asarray(F)
    lab = np.asarray(lab)
    n = len(F)
    if n < 3:
        return 0.0
    if n > max_points:
        idx = np.linspace(0, n - 1, max_points).astype(int)
        F, lab = F[idx], lab[idx]
        n = max_points
    d = np.sqrt(((F[:, None, :] - F[None, :, :]) ** 2).sum(axis=2))
    s = []
    for i in range(n):
        same = (lab == lab[i])
        same[i] = False
        if not same.any():
            continue
        a = d[i, same].mean()
        b = min(d[i, lab == j].mean() for j in set(lab) if j != lab[i])
        s.append((b - a) / max(a, b, 1e-12))
    return float(np.mean(s)) if s else 0.0


def _perm_p(a: np.ndarray, b: np.ndarray, iters: int = 5000) -> float:
    a, b = np.asarray(a), np.asarray(b)
    if len(a) < 3 or len(b) < 3:
        return float("nan")
    obs = abs(np.median(a) - np.median(b))
    pool = np.concatenate([a, b])
    rng = np.random.default_rng(SEED)
    hits = 0
    for _ in range(iters):
        idx = rng.permutation(len(pool))
        if abs(np.median(pool[idx[:len(a)]]) - np.median(pool[idx[len(a):]])) >= obs:
            hits += 1
    return (hits + 1) / (iters + 1)


# ---------------------------------------------------------------- main
def diarize(path: str, out_dir: str, k: int = 2, cut_dir: str | None = None) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    x = decode_audio(path)
    dur = len(x) / SR
    fr = frames(x)
    en = log_energy(fr)
    zm = zcr(fr)
    mf = mfcc(fr)
    pitch = f0_track(fr)
    mask = speech_mask(en, zm)
    wins = make_windows(x, mf, pitch, en, zm, mask)
    if len(wins) < 4:
        raise RuntimeError("not enough speech windows (%d)" % len(wins))

    F = _fill_nan(np.array([w.feats for w in wins]))
    Fz = (F - F.mean(axis=0)) / (F.std(axis=0) + 1e-9)
    lab, C = kmeans2(Fz, k=k)
    lab = smooth_labels(lab, min_run=2, k=k)

    # name clusters by first appearance: A/B/C...
    order = []
    for v in lab:
        if v not in order:
            order.append(int(v))
    names = {c: chr(ord("A") + i) for i, c in enumerate(order)}
    segs = []
    i = 0
    while i < len(lab):
        j = i
        while j < len(lab) and lab[j] == lab[i]:
            j += 1
        segs.append({
            "start": round(max(0.0, wins[i].start), 3),
            "end": round(min(dur, wins[j - 1].end), 3),
            "speaker": names[int(lab[i])],
            "windows": j - i,
        })
        i = j
    # merge very short turns into the previous one
    merged = []
    for s in segs:
        if merged and (s["end"] - s["start"]) < 0.6:
            merged[-1]["end"] = s["end"]
            merged[-1]["windows"] += s["windows"]
        else:
            merged.append(s)

    # metrics
    sil = silhouette(Fz, lab)
    C = C if C.shape[0] == k else C
    centroids = {c: Fz[lab == c].mean(axis=0) for c in set(lab)}
    within = float(np.mean([np.linalg.norm(Fz[i] - centroids[lab[i]]) for i in range(len(Fz))]))
    cs = list(centroids.values())
    between = float(np.linalg.norm(cs[0] - cs[1])) if len(cs) > 1 else 0.0
    fishers = float(between ** 2 / (within ** 2 + 1e-12))

    per = {}
    for c in sorted(set(lab)):
        sel = np.array([lab[i] == c for i in range(len(lab))])
        p = np.array([wins[i].feats[-4] for i in range(len(wins))])[sel]
        e = np.array([wins[i].feats[-2] for i in range(len(wins))])[sel]
        t = sum(s["end"] - s["start"] for s in segs if s["speaker"] == names[int(c)])
        per[names[int(c)]] = {
            "windows": int(sel.sum()),
            "speech_s": round(t, 1),
            "speech_frac": round(t / max(1e-9, dur), 3),
            "pitch_median_hz": round(float(np.nanmedian(p)), 1),
            "pitch_iqr_hz": [round(float(np.nanpercentile(p, 25)), 1), round(float(np.nanpercentile(p, 75)), 1)],
            "log_energy_median": round(float(np.median(e)), 2),
        }

    # permutation p-values between the two named speakers (pitch, energy)
    names_sorted = sorted(per)
    ppitch = penergy = float("nan")
    if len(names_sorted) == 2:
        a, b = names_sorted
        pa = np.array([wins[i].feats[-4] for i in range(len(wins)) if names[int(lab[i])] == a])
        pb = np.array([wins[i].feats[-4] for i in range(len(wins)) if names[int(lab[i])] == b])
        ea = np.array([wins[i].feats[-2] for i in range(len(wins)) if names[int(lab[i])] == a])
        eb = np.array([wins[i].feats[-2] for i in range(len(wins)) if names[int(lab[i])] == b])
        ppitch = _perm_p(pa[~np.isnan(pa)], pb[~np.isnan(pb)])
        penergy = _perm_p(ea, eb)

    report = {
        "tool": "mimesis.speakers",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "input": os.path.abspath(path),
        "duration_s": round(dur, 2),
        "sample_rate": SR,
        "k": k,
        "speech_s": round(float(mask.sum() * HOP / SR), 1),
        "speech_frac": round(float(mask.mean()), 3),
        "windows": len(wins),
        "segments": len(merged),
        "speakers": per,
        "separation": {
            "silhouette": round(sil, 3),
            "between_centroid": round(between, 3),
            "within_scatter": round(within, 3),
            "fisher_ratio": round(fishers, 2),
            "pitch_perm_p": None if math.isnan(ppitch) else round(ppitch, 4),
            "energy_perm_p": None if math.isnan(penergy) else round(penergy, 4),
        },
        "notes": [
            "Acoustic clustering only; A/B are arbitrary and stable for this run (seed fixed).",
            "silhouette near 0 means the two clusters are not well separated; >0.2 is clear.",
            "Live recordings vary; report numbers, not a verdict.",
        ],
    }

    with open(os.path.join(out_dir, "speakers.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    with open(os.path.join(out_dir, "segments.tsv"), "w", encoding="utf-8") as f:
        f.write("start_s\tend_s\tspeaker\twindows\n")
        for s in merged:
            f.write("%.3f\t%.3f\t%s\t%d\n" % (s["start"], s["end"], s["speaker"], s["windows"]))
    _write_svg(os.path.join(out_dir, "timeline.svg"), dur, merged)
    _write_report(os.path.join(out_dir, "report.md"), report, merged)

    if cut_dir:
        os.makedirs(cut_dir, exist_ok=True)
        for n, s in enumerate(merged):
            out = os.path.join(cut_dir, "%03d_%s_%07.2f-%07.2f.m4a" % (n, s["speaker"], s["start"], s["end"]))
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-ss", str(s["start"]), "-to", str(s["end"]),
                 "-i", str(path), "-vn", "-c:a", "aac", "-b:a", "128k", out],
                check=False, capture_output=True,
            )
        report["clips_dir"] = os.path.abspath(cut_dir)
        with open(os.path.join(out_dir, "speakers.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

    return report


def _write_svg(path: str, dur: float, segs: list[dict]) -> None:
    W, H = 1200, 160
    pad = 40
    colors = {"A": "#2b6cb0", "B": "#c05621", "C": "#2f855a", "D": "#6b46c1"}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">' % (W, H),
             '<rect width="100%%" height="100%%" fill="#fff"/>']
    for i in range(0, int(dur) + 1, max(1, int(dur // 12))):
        x = pad + (W - 2 * pad) * i / dur
        parts.append('<line x1="%.1f" y1="20" x2="%.1f" y2="%d" stroke="#eee"/>' % (x, x, H - 30))
        parts.append('<text x="%.1f" y="%d" font-size="11" fill="#666" text-anchor="middle">%d:%02d</text>'
                     % (x, H - 12, i // 60, i % 60))
    for s in segs:
        x = pad + (W - 2 * pad) * s["start"] / dur
        w = (W - 2 * pad) * (s["end"] - s["start"]) / dur
        y = 50 if s["speaker"] == "A" else 90
        parts.append('<rect x="%.1f" y="%d" width="%.1f" height="26" fill="%s" opacity="0.85">'
                     '<title>%s %.1f-%.1f s</title></rect>'
                     % (x, y, max(1.0, w), colors.get(s["speaker"], "#888"), s["speaker"], s["start"], s["end"]))
    parts.append('<text x="%d" y="36" font-size="11" fill="#333">speaker A</text>' % pad)
    parts.append('<text x="%d" y="76" font-size="11" fill="#333">speaker B</text>' % pad)
    parts.append("</svg>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))


def _write_report(path: str, r: dict, segs: list[dict]) -> None:
    sp = r["separation"]
    lines = [
        "# Speaker scenes — %s" % os.path.basename(r["input"]),
        "",
        "Generated %s by `mimesis.speakers` (numpy + ffmpeg; no pretrained model)." % r["generated_utc"],
        "",
        "## Numbers",
        "",
        "| field | value |",
        "|---|---|",
        "| duration | %.1f s |" % r["duration_s"],
        "| speech | %.1f s (%.1f%%) |" % (r["speech_s"], 100 * r["speech_frac"]),
        "| windows | %d |" % r["windows"],
        "| turns | %d |" % r["segments"],
        "| silhouette | %s |" % sp["silhouette"],
        "| between / within | %s / %s |" % (sp["between_centroid"], sp["within_scatter"]),
        "| Fisher ratio | %s |" % sp["fisher_ratio"],
        "| pitch perm p | %s |" % sp["pitch_perm_p"],
        "| energy perm p | %s |" % sp["energy_perm_p"],
        "",
        "## Speakers (A/B arbitrary)",
        "",
        "| speaker | windows | speech s | share | pitch median | pitch IQR | energy |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, v in sorted(r["speakers"].items()):
        lines.append("| %s | %d | %.1f | %.1f%% | %.1f Hz | %s | %.2f |" % (
            name, v["windows"], v["speech_s"], 100 * v["speech_frac"],
            v["pitch_median_hz"], v["pitch_iqr_hz"], v["log_energy_median"]))
    lines += ["", "## Notes", ""] + ["- " + n for n in r["notes"]]
    lines += ["", "Segments: `segments.tsv`; timeline: `timeline.svg`."]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":  # pragma: no cover
    import argparse
    ap = argparse.ArgumentParser(description="Two-speaker acoustic diarization (numpy + ffmpeg).")
    ap.add_argument("input")
    ap.add_argument("--out", default=None, help="output dir (default: next to input, <stem>_speakers)")
    ap.add_argument("--k", type=int, default=2)
    ap.add_argument("--cut-dir", default=None, help="write one audio clip per turn")
    a = ap.parse_args()
    out = a.out or (os.path.splitext(a.input)[0] + "_speakers")
    rep = diarize(a.input, out, k=a.k, cut_dir=a.cut_dir)
    print(json.dumps(rep["separation"], indent=2))
    print("speakers:", {k: v["speech_frac"] for k, v in rep["speakers"].items()})
    print("out:", out)
