#!/usr/bin/env python3
"""Hey, this is Ziggy. Calibration cross-check: Dan own channel vs Xmojo.

Held-out test owed by CALIBRATION-XMOJO-DEC22-2026-12-22.md: self-ID
there was only a sanity check on training clips. Here Dan McClellan
present on his own channel (hmqhsg2oZGk, @maklelan) is identified
against the Xmojo control profiles (Joe_present / Derek_present /
Dan_excerpted, Dan thr-balanced 0.429) built from excerpted clips.

Method identical to run_calibration.py: saved embeddings re-clustered
th=0.55, clusters >=5 clips named by size, Grok's
build_speaker_profiles(min_clips_per_speaker=5, exemplar_count=8),
identify at balanced (also high_precision / high_recall counts).
Aggregates only in JSON; centroids/exemplars (biometric) stay on
Pearl in profiles.npz. Recognition/measurement only, no cloning, no
generative model. Dan is a real human: no harassment, no casting.
Turn = SRT cue / pipeline segment, not a proven speaker change.

Usage (Pearl):
  cd ~/repos/mimesis_speaker
  .venv/bin/python run_calibration_dan_own_channel.py \
    --dan-folder mimesis_speaker_hmqhsg2oZGk_2026-12-22 \
    --out /tmp/calibration_dan_own_channel.json
"""
import argparse, collections, json, sys
from pathlib import Path

import numpy as np
from sklearn.cluster import AgglomerativeClustering

sys.path.insert(0, str(Path.home() / "repos/mimesis_speaker"))
from mimesis_speaker.calibrate import build_speaker_profiles, identify

OUT = Path.home() / "repos/dl_wm/outputs"
XMOJO_FOLDER = "mimesis_speaker_xpcwX-84EP0_2026-12-22"
XMOJO_NAMES = ["Joe_present", "Derek_present", "Dan_excerpted"]


def cluster_labels(emb, th=0.55):
    lab = AgglomerativeClustering(
        n_clusters=None, distance_threshold=th, metric="cosine",
        linkage="average").fit_predict(emb)
    return lab, collections.Counter(lab).most_common()


def named_labels(emb, names, th=0.55):
    """Top len(names) clusters get names (Xmojo control convention)."""
    lab, sizes = cluster_labels(emb, th)
    top = [c for c, _ in sizes[:len(names)]]
    name = {c: names[i] for i, c in enumerate(top)}
    return [name.get(l, "noise") for l in lab], sizes


def voice_labels(emb, th=0.55, min_voice=5):
    """Clusters >=min_voice named voice_01.. by size, rest noise."""
    lab, sizes = cluster_labels(emb, th)
    name, major = {}, []
    for c, n in sizes:
        if n >= min_voice:
            nm = f"voice_{len(major)+1:02d}"
            name[c] = nm
            major.append(nm)
        else:
            name[c] = "noise"
    return [name[l] for l in lab], sizes, major


def build(folder, voice):
    p = OUT / folder
    emb = np.load(p / "embeddings.npy")
    meta = json.loads((p / "clips.json").read_text())
    clips = [{"embedding": emb[i], "speaker": voice[i],
              "source": meta[i].get("source", folder)}
             for i in range(len(emb)) if voice[i] != "noise"]
    res = build_speaker_profiles(clips, min_clips_per_speaker=5,
                                 exemplar_count=8)
    return emb, meta, res


def profile_agg(res):
    return {k: {"n_clips": v.n_clips,
                "within_mean": round(v.within_mean, 4),
                "within_std": round(v.within_std, 4),
                "threshold_high_precision": round(v.threshold_high_precision, 4),
                "threshold_balanced": round(v.threshold_balanced, 4),
                "threshold_high_recall": round(v.threshold_high_recall, 4)}
            for k, v in res.profiles.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dan-folder", required=True)
    ap.add_argument("--out", default="/tmp/calibration_dan_own_channel.json")
    args = ap.parse_args()

    # Xmojo control profiles, rebuilt exactly as run_calibration.py
    x_emb = np.load(OUT / XMOJO_FOLDER / "embeddings.npy")
    x_voice, x_sizes = named_labels(x_emb, XMOJO_NAMES)
    _, _, x_res = build(XMOJO_FOLDER, x_voice)

    # Dan own channel: cluster, build own profiles, self-ID sanity
    d_emb = np.load(OUT / args.dan_folder / "embeddings.npy")
    d_voice, d_sizes, major = voice_labels(d_emb)
    _, _, d_res = build(args.dan_folder, d_voice)
    own = collections.Counter()
    for i, v in enumerate(d_voice):
        if v == "noise":
            continue
        r = identify(d_emb[i], d_res.profiles, operating_point="balanced")
        own[(v, r["speaker"] or "unknown")] += 1
    prof_dir = OUT / args.dan_folder / "profiles"
    prof_dir.mkdir(exist_ok=True)
    np.savez(prof_dir / "profiles.npz",
             **{f"{k}_centroid": v.centroid
                for k, v in d_res.profiles.items()},
             **{f"{k}_exemplars": np.stack(v.exemplars)
                for k, v in d_res.profiles.items()})

    # Cross-check: every Dan clip vs Xmojo profiles, all operating points
    cross = {}
    for op in ["balanced", "high_precision", "high_recall"]:
        per_voice = {}
        for v in major + ["noise", "ALL"]:
            idx = [i for i, x in enumerate(d_voice)
                   if v == "ALL" or x == v]
            if not idx:
                continue
            dec = collections.Counter()
            for i in idx:
                r = identify(d_emb[i], x_res.profiles, operating_point=op)
                dec[r["speaker"] or "unknown"] += 1
            per_voice[v] = {"n": len(idx),
                            "decisions_vs_xmojo_profiles": dict(dec)}
        cross[op] = per_voice

    # Score distribution vs each Xmojo centroid (aggregate only)
    def norm(v):
        return v / np.linalg.norm(v)
    scores = {}
    for name, prof in x_res.profiles.items():
        s = np.array([float(norm(d_emb[i]) @ norm(prof.centroid))
                      for i in range(len(d_emb))])
        scores[name] = {
            "mean": round(float(s.mean()), 4),
            "median": round(float(np.median(s)), 4),
            "p10": round(float(np.percentile(s, 10)), 4),
            "p90": round(float(np.percentile(s, 90)), 4),
            "frac_above_balanced_thr": round(
                float((s >= prof.threshold_balanced).mean()), 4),
            "threshold_balanced": round(prof.threshold_balanced, 4),
        }
    # Centroid cosines Dan voices vs Xmojo profiles (aggregate)
    cent_cos = {}
    for dv, dprof in d_res.profiles.items():
        cent_cos[dv] = {
            xn: round(float(norm(dprof.centroid) @ norm(xp.centroid)), 4)
            for xn, xp in x_res.profiles.items()}

    agg = {
        "dan_folder": args.dan_folder, "n_embeddings": int(len(d_emb)),
        "cluster_sizes_top": [[int(c), int(n)] for c, n in d_sizes[:8]],
        "major_voices": major,
        "global_between_mean": round(d_res.global_between_mean, 4),
        "global_between_std": round(d_res.global_between_std, 4),
        "dan_profiles": profile_agg(d_res),
        "self_identify_balanced": {f"{a}->{b}": n
                                   for (a, b), n in sorted(own.items())},
        "xmojo_profiles": profile_agg(x_res),
        "cross_dan_vs_xmojo": cross,
        "score_vs_xmojo_centroids_all_dan_clips": scores,
        "centroid_cosines_dan_vs_xmojo": cent_cos,
        "definitions": "th=0.55 re-clustering; balanced identify vs "
                       "Joe/Derek/Dan_excerpted profiles; aggregates "
                       "only, embeddings/centroids stay on Pearl; "
                       "recognition only, no cloning",
    }
    (prof_dir / "calibration_aggregates.json").write_text(
        json.dumps(agg, indent=1))
    Path(args.out).write_text(json.dumps(agg, indent=1))
    print(json.dumps(agg, indent=1))
    print("wrote", args.out)


if __name__ == "__main__":
    main()
