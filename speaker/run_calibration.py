#!/usr/bin/env python3
"""Hey, this is Ziggy. Run Grok's calibrate.py on saved embeddings.

Replicable: re-clusters saved embeddings at th=0.55 (same as the
scenes-by-voice runs), labels clusters by size exactly as those runs
did, builds calibrated profiles, and writes aggregate-only JSON.
Centroids/exemplars (biometric) stay on Pearl in profiles.npz.
Recognition/measurement only. No cloning, no generative model.
Real humans in the Xmojo control: not to be harassed, no robot casting.
Turn = SRT cue / pipeline segment, not a proven speaker change.
"""
import collections, json, sys
from pathlib import Path
import numpy as np
from sklearn.cluster import AgglomerativeClustering

sys.path.insert(0, str(Path.home() / "repos/mimesis_speaker"))
from mimesis_speaker.calibrate import build_speaker_profiles, identify

OUT = Path.home() / "repos/dl_wm/outputs"
JOBS = {
    "xmojo_xpcwX-84EP0": ("mimesis_speaker_xpcwX-84EP0_2026-12-22",
                           ["Joe_present", "Derek_present", "Dan_excerpted"]),
    "strange_act_dec22_AgNd5Qb1noE": ("mimesis_speaker_AgNd5Qb1noE_2026-12-22",
                                       ["voice_01", "voice_02", "voice_03"]),
}

def labels_for(emb, names, th=0.55):
    lab = AgglomerativeClustering(n_clusters=None, distance_threshold=th,
                                  metric="cosine", linkage="average").fit_predict(emb)
    sizes = collections.Counter(lab)
    top = [c for c, _ in sizes.most_common(len(names))]
    name = {c: names[i] for i, c in enumerate(top)}
    return [name.get(l, "noise") for l in lab], sizes.most_common()

results, all_profiles = {}, {}
for job, (folder, names) in JOBS.items():
    p = OUT / folder
    emb = np.load(p / "embeddings.npy")
    clips_meta = json.loads((p / "clips.json").read_text())
    voice, sizes = labels_for(emb, names)
    clips = [{"embedding": emb[i], "speaker": voice[i],
              "source": clips_meta[i].get("source", folder)}
             for i in range(len(emb)) if voice[i] != "noise"]
    res = build_speaker_profiles(clips, min_clips_per_speaker=5, exemplar_count=8)
    all_profiles[job] = res.profiles
    # sanity: re-identify own clips (aggregate rates only)
    own = collections.Counter()
    for c in clips:
        r = identify(c["embedding"], res.profiles, operating_point="balanced")
        own[(c["speaker"], r["speaker"] or "unknown")] += 1
    prof_dir = p / "profiles"; prof_dir.mkdir(exist_ok=True)
    np.savez(prof_dir / "profiles.npz",
             **{f"{k}_centroid": v.centroid for k, v in res.profiles.items()},
             **{f"{k}_exemplars": np.stack(v.exemplars) for k, v in res.profiles.items()})
    agg = {
        "folder": folder, "n_embeddings": int(len(emb)),
        "cluster_sizes_top": [[int(c), int(n)] for c, n in sizes[:6]],
        "global_between_mean": round(res.global_between_mean, 4),
        "global_between_std": round(res.global_between_std, 4),
        "profiles": {k: {"n_clips": v.n_clips,
                         "within_mean": round(v.within_mean, 4),
                         "within_std": round(v.within_std, 4),
                         "threshold_high_precision": round(v.threshold_high_precision, 4),
                         "threshold_balanced": round(v.threshold_balanced, 4),
                         "threshold_high_recall": round(v.threshold_high_recall, 4)}
                     for k, v in res.profiles.items()},
        "self_identify_balanced": {f"{a}->{b}": n for (a, b), n in sorted(own.items())},
    }
    (prof_dir / "calibration_aggregates.json").write_text(json.dumps(agg, indent=1))
    results[job] = agg
    print(job, json.dumps(agg, indent=1))

# Cross-check: Dec 22 voices against Xmojo control profiles (aggregate only)
p = OUT / JOBS["strange_act_dec22_AgNd5Qb1noE"][0]
emb = np.load(p / "embeddings.npy")
voice, _ = labels_for(emb, JOBS["strange_act_dec22_AgNd5Qb1noE"][1])
cross = {}
for v in ["voice_01", "voice_02"]:
    idx = [i for i, x in enumerate(voice) if x == v]
    dec = collections.Counter()
    for i in idx:
        r = identify(emb[i], all_profiles["xmojo_xpcwX-84EP0"], operating_point="balanced")
        dec[r["speaker"] or "unknown"] += 1
    cross[v] = {"n": len(idx), "decisions_vs_xmojo_profiles": dict(dec)}
print("cross_dec22_vs_xmojo", json.dumps(cross, indent=1))
Path("/tmp/calibration_results.json").write_text(
    json.dumps({"jobs": results, "cross_dec22_vs_xmojo": cross}, indent=1))
