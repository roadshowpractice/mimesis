#!/usr/bin/env python3
"""Generic scenes-by-voice runner using Grok's mimesis_speaker package.

Helper cobbled by Ziggy (Justin's Muse) 2026-12-22 at Justin's direction:
"small helper scripts ... replicable or worthless."
Generalizes run_mimesis_speaker_xmojo.py + group_scenes_by_voice.py:
no known-speaker seeds, no baked-in labels. Clusters are voice_01, voice_02...
by size; naming a voice is a human/designator call, not this script's.

Method (identical to Xmojo control for comparability):
SRT cues merged across gaps <0.4s into runs, runs split <=12s pieces
(>=4s kept), 3.0s midpoint clip per piece, WeSpeaker ResNet34 256-dim
embeddings, agglomerative cosine clustering, threshold sweep.
Main threshold 0.55 (Xmojo: README 0.40 over-split 77, 0.55 -> 3 voices).
Cohesion = mean cosine of a cluster's clips to its own centroid.
Turn = SRT cue / pipeline segment, NOT a proven speaker change.
Embeddings are biometric fingerprints: keep embeddings.npy local/private,
publish aggregates only.

Usage (Pearl):
  ~/repos/mimesis_speaker/.venv/bin/python run_scenes_by_voice.py \
    --mp4 <video.mp4> --srt <video.srt> --out <outdir> \
    --video-id AgNd5Qb1noE --duration 5236.9 --scene-cuts "" \
    --package ~/repos/mimesis_speaker
--scene-cuts: comma-separated cut times in seconds ("" = one scene).
"""
from __future__ import annotations
import argparse, collections, json, re, subprocess, sys
from pathlib import Path

import numpy as np
from sklearn.cluster import AgglomerativeClustering


def parse_srt(p: Path):
    segs = []
    for b in re.split(r"\n\n+", p.read_text().strip()):
        m = re.search(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", b)
        if not m:
            continue
        g = list(map(int, m.groups()))
        s = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        e = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        segs.append({"start": s, "end": e, "text": " ".join(b.splitlines()[2:])})
    return segs


def make_segments(cues, video_id):
    runs, cur = [], [cues[0]]
    for prev, c in zip(cues, cues[1:]):
        if c["start"] - prev["end"] < 0.4:
            cur.append(c)
        else:
            runs.append(cur); cur = [c]
    runs.append(cur)
    pieces = []
    for run in runs:
        start, end = run[0]["start"], run[-1]["end"]
        t = start
        while end - t > 12.0:
            pieces.append((t, t + 12.0)); t += 12.0
        if end - t >= 4.0:
            pieces.append((t, end))
        elif pieces and end - pieces[-1][0] <= 16.0 and pieces[-1][1] == t:
            pieces[-1] = (pieces[-1][0], end)
    segs = []
    for s, e in pieces:
        text = " ".join(c["text"] for c in cues if s <= c["start"] < e)
        segs.append({"start": round(s, 2), "end": round(e, 2),
                     "source": video_id, "text": text[:300]})
    return runs, segs


def norm(v):
    return v / np.linalg.norm(v)


def profiles_for(labels, emb, clips, duration, min_voice=5):
    sizes = collections.Counter(labels)
    order = [c for c, _ in sizes.most_common()]
    name, major = {}, []
    for c in order:
        if sizes[c] >= min_voice:
            nm = f"voice_{len(major)+1:02d}"
            name[c] = nm; major.append(nm)
        else:
            name[c] = "noise"
    voice = [name[l] for l in labels]
    nbins = int(duration // 900) + 1
    profiles, centroids = {}, {}
    for who in major + (["noise"] if "noise" in voice else []):
        idx = [j for j, v in enumerate(voice) if v == who]
        cent = norm(emb[idx].mean(axis=0)); centroids[who] = cent
        cohesion = float(np.mean([float(norm(emb[j]) @ cent) for j in idx]))
        words = sum(len(clips[j]["text"].split()) for j in idx)
        talk = sum(clips[j]["end"] - clips[j]["start"] for j in idx)
        bins = collections.Counter(int(clips[j]["midpoint"] // 900) for j in idx)
        profiles[who] = {
            "clips": len(idx), "share_pct": round(100 * len(idx) / len(clips), 1),
            "first_sec": round(min(clips[j]["midpoint"] for j in idx)),
            "last_sec": round(max(clips[j]["midpoint"] for j in idx)),
            "bins_15min": {str(k): bins.get(k, 0) for k in range(nbins)},
            "words_in_segments": words, "segment_sec": round(talk),
            "words_per_segment_min": round(words / (talk / 60)) if talk else None,
            "mean_cosine_to_centroid_cohesion": round(cohesion, 3),
            "examples": [{"midpoint": round(clips[j]["midpoint"]),
                          "text": clips[j]["text"][:140]} for j in idx[:3]],
        }
    cos = {f"{a} vs {b}": round(float(centroids[a] @ centroids[b]), 3)
           for a in centroids for b in centroids if a < b}
    return voice, profiles, cos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mp4", required=True)
    ap.add_argument("--srt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--video-id", required=True)
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--scene-cuts", default="")
    ap.add_argument("--package", default=str(Path.home() / "repos/mimesis_speaker"))
    ap.add_argument("--threshold", type=float, default=0.55)
    a = ap.parse_args()

    sys.path.insert(0, a.package)
    from mimesis_speaker import extract_midpoint_clips, compute_embeddings

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    wav = out / f"{a.video_id}_16k_mono.wav"
    if not wav.exists():
        print("extracting wav...", flush=True)
        subprocess.run(["ffmpeg", "-y", "-i", a.mp4, "-ac", "1", "-ar", "16000",
                        "-acodec", "pcm_s16le", str(wav)],
                       check=True, capture_output=True)
    cues = parse_srt(Path(a.srt))
    runs, segs = make_segments(cues, a.video_id)
    print(f"cues={len(cues)} runs={len(runs)} segments={len(segs)}", flush=True)
    (out / "segments.json").write_text(json.dumps(segs, indent=1))

    clips = extract_midpoint_clips(segs, audio_path=wav, window_sec=3.0,
                                   output_dir=out / "midpoint_clips")
    print(f"clips={len(clips)}", flush=True)
    embedded = compute_embeddings(clips, model_name="wespeaker-resnet34", device="cpu")
    ok = [c for c in embedded if "embedding" in c]
    print(f"embedded={len(ok)} dim={ok[0]['embedding_dim'] if ok else 0}", flush=True)
    emb = np.stack([norm(np.asarray(c["embedding"], dtype=float)) for c in ok])
    np.save(out / "embeddings.npy", emb)
    clips_json = [{k: v for k, v in c.items()
                   if k not in ("embedding", "embedding_raw")} for c in ok]
    (out / "clips.json").write_text(json.dumps(clips_json, indent=1, default=str))

    sweep = {}
    for th in [0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60]:
        lab = AgglomerativeClustering(n_clusters=None, distance_threshold=th,
                                      metric="cosine", linkage="average").fit_predict(emb)
        sizes = sorted(collections.Counter(lab).values(), reverse=True)
        sweep[str(th)] = {"n_clusters": len(sizes), "sizes": sizes}
        print(f"th={th}: n={len(sizes)} sizes={sizes}", flush=True)

    labels = AgglomerativeClustering(n_clusters=None, distance_threshold=a.threshold,
                                     metric="cosine", linkage="average").fit_predict(emb)
    voice, profiles, cos = profiles_for(labels, emb, clips_json, a.duration)

    cuts = [float(x) for x in a.scene_cuts.split(",") if x.strip()]
    starts = [0.0] + cuts
    scenes = []
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else a.duration
        inside = [voice[j] for j, c in enumerate(clips_json) if s <= c["midpoint"] < e]
        cnt = collections.Counter(inside)
        scenes.append({"scene": i + 1, "start_sec": round(s, 2), "end_sec": round(e, 2),
                       "dur_sec": round(e - s, 2), "clips": len(inside),
                       "voice_clips": dict(cnt.most_common()),
                       "dominant_voice": cnt.most_common(1)[0][0] if cnt else "none"})
    for who, p in profiles.items():
        p["scenes_dominant"] = sum(1 for s in scenes if s["dominant_voice"] == who)
        p["scene_sec_dominant"] = round(sum(s["dur_sec"] for s in scenes
                                            if s["dominant_voice"] == who))

    result = {"video": a.video_id, "duration_sec": a.duration,
              "cues_turns": len(cues), "runs": len(runs), "segments": len(segs),
              "clips": len(ok), "threshold": a.threshold, "sweep": sweep,
              "centroid_cosines": cos, "profiles": profiles, "scenes": scenes,
              "scene_dominant_counts": dict(collections.Counter(
                  s["dominant_voice"] for s in scenes)),
              "definitions": "turn=SRT cue, not proven speaker change; "
                             "cohesion=mean cosine clip->own centroid; "
                             "noise=clusters <5 clips aggregated"}
    (out / "scene_voice_groups.json").write_text(json.dumps(result, indent=1))
    print(json.dumps({k: result[k] for k in
                      ("cues_turns", "runs", "segments", "clips",
                       "centroid_cosines", "profiles", "scene_dominant_counts")}, indent=1))
    print("wrote", out / "scene_voice_groups.json")


if __name__ == "__main__":
    main()
