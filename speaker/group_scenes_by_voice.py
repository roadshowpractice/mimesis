#!/usr/bin/env python3
"""Group Xmojo scenes by mimesis_speaker voice (Joe/Derek/Dan) + voice profiles.
Helper cobbled by Ziggy (Justin's Muse) 2026-12-22, at Justin's direction.
Inputs (Pearl): embeddings.npy + clips.json from mimesis_speaker run;
ffmpeg-scenes.log for scene cut times. Clustering: agglomerative cosine
distance th=0.55, same as MIMESIS-SPEAKER-XMOJO-2026-12-22.md.
Labels by cluster size/span matching that write-up (343 Joe, 266 Derek, 87 Dan).
"""
import json, re, pathlib, collections
import numpy as np
from sklearn.cluster import AgglomerativeClustering

BASE = pathlib.Path.home() / "repos/dl_wm/outputs/mimesis_speaker_xpcwX-84EP0_2026-12-22"
SCENE_LOG = pathlib.Path.home() / "repos/dl_wm/outputs/mimesis_xpcwX-84EP0_2026-12-21/ffmpeg-scenes.log"
OUT = BASE / "scene_voice_groups.json"
DURATION = 8001.25

emb = np.load(BASE / "embeddings.npy")
clips = json.load(open(BASE / "clips.json"))
labels = AgglomerativeClustering(n_clusters=None, distance_threshold=0.55,
                                 metric="cosine", linkage="average").fit_predict(emb)
sizes = collections.Counter(labels)
top = [c for c, _ in sizes.most_common(3)]
# largest=Joe, 2nd=Derek, 3rd=Dan per 2026-12-22 write-up (343/266/87)
name = {top[0]: "Joe_present", top[1]: "Derek_present", top[2]: "Dan_excerpted"}
voice = [name.get(l, "noise") for l in labels]

# scene cut times: frame=N ... time=HH:MM:SS.xx first occurrence per N
cuts = {}
for m in re.finditer(r"frame=\s*(\d+).*?time=(\d+):(\d+):([\d.]+)", SCENE_LOG.read_text(errors="ignore")):
    n = int(m.group(1))
    if n not in cuts:
        cuts[n] = int(m.group(2)) * 3600 + int(m.group(3)) * 60 + float(m.group(4))
starts = [0.0] + [cuts[i] for i in sorted(cuts)]  # 33 of 46 cut times recoverable; log progress overwrote 13
scenes = []
for i, s in enumerate(starts):
    e = starts[i + 1] if i + 1 < len(starts) else DURATION
    inside = [voice[j] for j, c in enumerate(clips) if s <= c["midpoint"] < e]
    cnt = collections.Counter(inside)
    dom = cnt.most_common(1)[0][0] if cnt else "none"
    scenes.append({"scene": i + 1, "start_sec": round(s, 2), "end_sec": round(e, 2),
                   "dur_sec": round(e - s, 2), "clips": len(inside),
                   "voice_clips": dict(cnt), "dominant_voice": dom})

def norm(v): return v / np.linalg.norm(v)
profiles = {}
centroids = {}
for who in ["Joe_present", "Derek_present", "Dan_excerpted", "noise"]:
    idx = [j for j, v in enumerate(voice) if v == who]
    if not idx: continue
    cent = norm(emb[idx].mean(axis=0)); centroids[who] = cent
    cohesion = float(np.mean([float(norm(emb[j]) @ cent) for j in idx]))
    words = sum(len(clips[j]["text"].split()) for j in idx)
    talk = sum(clips[j]["end"] - clips[j]["start"] for j in idx)
    bins = collections.Counter(int(clips[j]["midpoint"] // 900) for j in idx)
    profiles[who] = {
        "clips": len(idx), "share_pct": round(100 * len(idx) / len(clips), 1),
        "first_sec": round(min(clips[j]["midpoint"] for j in idx)),
        "last_sec": round(max(clips[j]["midpoint"] for j in idx)),
        "bins_15min": {str(k): bins.get(k, 0) for k in range(9)},
        "words_in_segments": words, "segment_sec": round(talk),
        "words_per_segment_min": round(words / (talk / 60)) if talk else None,
        "mean_cosine_to_centroid": round(cohesion, 3),
        "scenes_dominant": sum(1 for s in scenes if s["dominant_voice"] == who),
        "scene_sec_dominant": round(sum(s["dur_sec"] for s in scenes if s["dominant_voice"] == who)),
    }
cos = {f"{a} vs {b}": round(float(centroids[a] @ centroids[b]), 3)
       for a in centroids for b in centroids if a < b}
result = {"video": "xpcwX-84EP0", "threshold": 0.55, "clips": len(clips),
          "cluster_sizes_top": [sizes[c] for c in top],
          "centroid_cosines": cos, "profiles": profiles, "scenes": scenes,
          "scene_dominant_counts": dict(collections.Counter(s["dominant_voice"] for s in scenes))}
OUT.write_text(json.dumps(result, indent=1))
print(json.dumps({k: result[k] for k in ("cluster_sizes_top", "centroid_cosines", "profiles", "scene_dominant_counts")}, indent=1))
print("scenes", len(scenes), "first cuts", starts[:5], "last", starts[-1:])
