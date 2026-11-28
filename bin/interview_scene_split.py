#!/usr/bin/env python3
"""interview_scene_split.py — split an interview into non-overlapping speaker scenes,
using the expectation that the two speakers ALTERNATE.

Reuses mimesis.speakers for the acoustic front end (numpy + ffmpeg), then adds an
alternation prior the generic diarizer lacks:

  windows 1.2 s / 0.6 s hop -> features (MFCC, F0, energy, ZCR)
  k-means (2) -> two voice clusters
  HMM/Viterbi with a turn-length prior (--mean-turn, default 12 s)
  enforce: contiguous, non-overlapping scenes; scenes strictly alternate A/B;
           scenes shorter than --min-scene are absorbed into a neighbour.

Outputs: scenes.tsv, scenes.json, report.md, timeline.svg; optional --cut-dir
audio clip per scene. --srt maps subtitle text to each scene.

This is a scene/turn splitter, not speaker identification. A/B are arbitrary.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from mimesis import speakers as sp  # noqa: E402


def parse_srt(path):
    ts = re.compile(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})")

    def sec(g):
        return int(g[0]) * 3600 + int(g[1]) * 60 + int(g[2]) + int(g[3]) / 1000.0

    rows, cur = [], None
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        m = ts.search(line)
        if m:
            if cur:
                rows.append(cur)
            g = m.groups()
            cur = {"start": sec(g[:4]), "end": sec(g[4:]), "text": []}
        elif cur is not None:
            if line.strip():
                cur["text"].append(re.sub(r"<[^>]+>", "", line.strip()))
            elif cur["text"]:
                rows.append(cur)
                cur = None
    if cur:
        rows.append(cur)
    for r in rows:
        r["text"] = " ".join(r["text"]).strip()
    return rows


def viterbi(emit, p_switch):
    """Two-state Viterbi. emit[t,s] = log emission; p_switch per window."""
    n, k = emit.shape
    log_switch, log_stay = math.log(p_switch), math.log(1.0 - p_switch)
    dp = np.full((n, k), -1e18)
    back = np.zeros((n, k), dtype=np.int8)
    dp[0] = math.log(1.0 / k) + emit[0]
    trans = np.array([[log_stay, log_switch], [log_switch, log_stay]])
    for t in range(1, n):
        for s in range(k):
            cand = dp[t - 1] + trans[:, s]
            back[t, s] = int(np.argmax(cand))
            dp[t, s] = cand[back[t, s]] + emit[t, s]
    path = np.zeros(n, dtype=int)
    path[-1] = int(np.argmax(dp[-1]))
    for t in range(n - 1, 0, -1):
        path[t - 1] = back[t, path[t]]
    return path


def runs(path):
    out, i = [], 0
    while i < len(path):
        j = i + 1
        while j < len(path) and path[j] == path[i]:
            j += 1
        out.append([i, j, int(path[i])])
        i = j
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Alternating-speaker scene splitter for interviews")
    ap.add_argument("input")
    ap.add_argument("--out", default=None)
    ap.add_argument("--srt", default=None)
    ap.add_argument("--mean-turn", type=float, default=12.0,
                    help="expected mean turn length in seconds (default 12)")
    ap.add_argument("--min-scene", type=float, default=2.0,
                    help="merge scenes shorter than this (default 2 s)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--cut-dir", default=None, help="write one audio clip per scene")
    a = ap.parse_args(argv)

    out = Path(a.out) if a.out else Path(a.input).with_name(Path(a.input).stem + "_scenes")
    out.mkdir(parents=True, exist_ok=True)
    path_in = str(a.input)

    x = sp.decode_audio(path_in)
    dur = len(x) / sp.SR
    fr = sp.frames(x)
    en = sp.log_energy(fr)
    zm = sp.zcr(fr)
    mf_parts = []
    for s0 in range(0, len(fr), 4000):
        mf_parts.append(sp.mfcc(fr[s0:s0 + 4000]))
    mf = np.vstack(mf_parts)
    # f0_track allocates a large complex FFT per call; chunk it so the 3.2 GB
    # box does not swap when a full episode is analysed.
    pitch_parts = []
    for s0 in range(0, len(fr), 4000):
        pitch_parts.append(sp.f0_track(fr[s0:s0 + 4000]))
    pitch = np.concatenate(pitch_parts)
    mask = sp.speech_mask(en, zm)
    wins = sp.make_windows(x, mf, pitch, en, zm, mask)
    if len(wins) < 6:
        raise SystemExit("not enough speech windows")

    F = sp._fill_nan(np.array([w.feats for w in wins]))
    Fz = (F - F.mean(axis=0)) / (F.std(axis=0) + 1e-9)
    lab, C = sp.kmeans2(Fz, k=2)
    lab = sp.smooth_labels(lab, min_run=2, k=2)

    dists = ((Fz[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
    sigma2 = max(float(np.median(dists.min(axis=1))), 1e-6)
    emit = -0.5 * dists / sigma2

    hop_s = 0.6
    p_switch = min(0.40, max(0.005, hop_s / max(a.mean_turn, 1.0)))
    path = viterbi(emit, p_switch)

    # soft confidence per window
    logz = np.log(np.exp(emit - emit.max(axis=1, keepdims=True)).sum(axis=1)) + emit.max(axis=1)
    prob = np.exp(emit - logz[:, None])

    scenes = []
    for i, j, s in runs(path):
        scenes.append({
            "start": max(0.0, wins[i].start),
            "end": min(dur, wins[j - 1].end),
            "speaker": chr(ord("A") + s),
            "confidence": round(float(np.mean(prob[i:j, s])), 3),
            "windows": j - i,
        })

    # Make contiguous: boundary midway through the overlap of consecutive windows.
    for k in range(len(scenes) - 1):
        b = (scenes[k]["end"] + scenes[k + 1]["start"]) / 2.0
        scenes[k]["end"] = b
        scenes[k + 1]["start"] = b
    if scenes:
        scenes[0]["start"] = 0.0
        scenes[-1]["end"] = dur

    def merge_pair(i):
        scenes[i]["end"] = scenes[i + 1]["end"]
        scenes[i]["windows"] += scenes[i + 1]["windows"]
        scenes[i]["confidence"] = round((scenes[i]["confidence"] + scenes[i + 1]["confidence"]) / 2, 3)
        del scenes[i + 1]

    changed = True
    while changed and len(scenes) > 1:
        changed = False
        # same speaker adjacent -> merge
        for i in range(len(scenes) - 1):
            if scenes[i]["speaker"] == scenes[i + 1]["speaker"]:
                merge_pair(i)
                changed = True
                break
        if changed:
            continue
        # short scenes -> absorb into the longer neighbour
        short = [i for i, s in enumerate(scenes) if s["end"] - s["start"] < a.min_scene]
        if short:
            i = short[0]
            if i == 0:
                merge_pair(0)
            elif i == len(scenes) - 1:
                merge_pair(len(scenes) - 2)
            else:
                left = scenes[i - 1]["end"] - scenes[i - 1]["start"]
                right = scenes[i + 1]["end"] - scenes[i + 1]["start"]
                merge_pair(i - 1 if left >= right else i)
            changed = True

    # final strict-alternation check/repair
    i = 0
    while i < len(scenes) - 1:
        if scenes[i]["speaker"] == scenes[i + 1]["speaker"]:
            merge_pair(i)
        else:
            i += 1

    # text mapping
    srt_rows = []
    if a.srt:
        cue_rows = parse_srt(a.srt)
        for idx, s in enumerate(scenes, 1):
            words = [c["text"] for c in cue_rows if c["start"] < s["end"] and c["end"] > s["start"]]
            s["text"] = " ".join(words).strip()
            s["words"] = len(re.findall(r"[A-Za-z0-9']+", s["text"]))
            s["questions"] = s["text"].count("?")
        srt_rows = cue_rows

    speakers = {}
    for s in scenes:
        spk = speakers.setdefault(s["speaker"], {"scenes": 0, "talk_s": 0.0, "words": 0, "questions": 0})
        spk["scenes"] += 1
        spk["talk_s"] += s["end"] - s["start"]
        spk["words"] += s.get("words", 0)
        spk["questions"] += s.get("questions", 0)
    for spk in speakers.values():
        spk["talk_s"] = round(spk["talk_s"], 1)

    alternates = all(scenes[i]["speaker"] != scenes[i + 1]["speaker"] for i in range(len(scenes) - 1))
    doc = {
        "tool": "interview_scene_split",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "input": os.path.abspath(path_in),
        "duration_s": round(dur, 2),
        "params": {"mean_turn_s": a.mean_turn, "min_scene_s": a.min_scene,
                   "hop_s": hop_s, "p_switch": round(p_switch, 4), "seed": a.seed},
        "windows": len(wins),
        "scenes": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items()}
                   for s in scenes],
        "scene_count": len(scenes),
        "alternates": alternates,
        "speakers": speakers,
        "separation": {
            "silhouette": round(sp.silhouette(Fz, lab), 3),
            "between_centroid": round(float(np.linalg.norm(C[0] - C[1])), 3),
            "sigma2": round(sigma2, 3),
        },
        "notes": [
            "HMM alternation prior: p_switch = hop/mean_turn; scenes are non-overlapping runs.",
            "A/B are arbitrary; no names or identity claims.",
            "Short scenes are absorbed; overlapping speech is not split.",
        ],
    }

    with open(out / "scenes.json", "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2)
    with open(out / "scenes.tsv", "w", encoding="utf-8") as fh:
        fh.write("scene\tstart_s\tend_s\tduration_s\tspeaker\tconfidence\twords\tquestions\ttext\n")
        for n, s in enumerate(scenes, 1):
            text = (s.get("text", "") or "").replace("\t", " ").replace("\n", " ")
            fh.write(f"{n}\t{s['start']:.3f}\t{s['end']:.3f}\t{s['end']-s['start']:.3f}\t"
                     f"{s['speaker']}\t{s['confidence']}\t{s.get('words','')}\t{s.get('questions','')}\t{text}\n")

    lines = [
        "# Interview scenes — alternating-speaker split",
        "",
        f"- input: `{path_in}`",
        f"- duration: {doc['duration_s']} s; windows: {doc['windows']}",
        f"- mean-turn prior: {a.mean_turn} s; p_switch: {doc['params']['p_switch']}; "
        f"min scene: {a.min_scene} s",
        f"- scenes: {len(scenes)}; strictly alternating: {'yes' if alternates else 'NO'}",
        f"- separation: silhouette {doc['separation']['silhouette']}, "
        f"between {doc['separation']['between_centroid']}",
        "",
        "| scene | start | end | dur | speaker | conf | words | ? |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for n, s in enumerate(scenes, 1):
        lines.append(f"| {n} | {s['start']:.1f} | {s['end']:.1f} | {s['end']-s['start']:.1f} | "
                     f"{s['speaker']} | {s['confidence']} | {s.get('words','')} | {s.get('questions','')} |")
    lines += ["", "## Method", "",
              "mimesis.speakers front end (MFCC/F0/energy windows, k-means 2) + two-state "
              "Viterbi with a turn-length prior; contiguous non-overlapping scenes; short "
              "scenes absorbed; strict A/B alternation.",
              "", "A/B are arbitrary; this is a scene splitter, not identity.", ""]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")

    # simple keyed timeline
    W, H, pad = 1200, 150, 40
    colors = {"A": "#2b6cb0", "B": "#c05621"}
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">',
             '<rect width="100%" height="100%" fill="#fff"/>']
    for s in scenes:
        x = pad + (W - 2 * pad) * s["start"] / max(dur, 1e-9)
        w = max(1.0, (W - 2 * pad) * (s["end"] - s["start"]) / max(dur, 1e-9))
        y = 45 if s["speaker"] == "A" else 85
        parts.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="24" '
                     f'fill="{colors[s["speaker"]]}" opacity="0.85"><title>scene {s["speaker"]} '
                     f'{s["start"]:.1f}-{s["end"]:.1f}s</title></rect>')
    parts += [f'<text x="{pad}" y="32" font-size="11">speaker A</text>',
              f'<text x="{pad}" y="72" font-size="11">speaker B</text>',
              "</svg>"]
    (out / "timeline.svg").write_text("\n".join(parts), encoding="utf-8")

    if a.cut_dir:
        cdir = Path(a.cut_dir); cdir.mkdir(parents=True, exist_ok=True)
        for n, s in enumerate(scenes, 1):
            clip = cdir / f"{n:03d}_{s['speaker']}_{s['start']:.2f}-{s['end']:.2f}.m4a"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{s['start']:.3f}",
                            "-to", f"{s['end']:.3f}", "-i", path_in, "-vn",
                            "-c:a", "aac", "-b:a", "128k", str(clip)], capture_output=True)
        doc["clips_dir"] = str(cdir)
        with open(out / "scenes.json", "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=2)

    print(json.dumps({"out": str(out), "scene_count": len(scenes), "alternates": alternates,
                      "speakers": speakers}, indent=1))


if __name__ == "__main__":
    main()
