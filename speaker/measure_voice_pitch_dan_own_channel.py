#!/usr/bin/env python3
"""Hey, this is Ziggy. Speaking pitch (F0), Dan own channel hmqhsg2oZGk.

Same method as measure_voice_pitch.py (Xmojo control: excerpted Dan
median 116.5 Hz): imports its clip_pitch/aggregate unchanged --
40 ms frames / 10 ms hop, RMS gate, normalized autocorrelation
60-400 Hz, clarity >= 0.60, octave guard, per-clip median voiced F0,
per-voice aggregate of clip medians. Clips assigned by re-clustering
saved embeddings th=0.55, voices >=5 clips named voice_01.. by size
(matching run_scenes_by_voice.py). Also reports ALL clips pooled.
Aggregates only. Recognition/measurement only, no cloning. Dan is a
real human: no harassment, no casting. Speaking pitch != singing fach.

Usage (Pearl):
  cd ~/repos/mimesis_speaker
  .venv/bin/python measure_voice_pitch_dan_own_channel.py \
    --folder mimesis_speaker_hmqhsg2oZGk_2026-12-22 \
    --out /tmp/voice_pitch_dan_own_channel.json
"""
import argparse, collections, json, sys
from pathlib import Path

import numpy as np
from sklearn.cluster import AgglomerativeClustering

sys.path.insert(0, str(Path.home() / "repos/mimesis_speaker"))
from measure_voice_pitch import aggregate, clip_pitch

OUT = Path.home() / "repos/dl_wm/outputs"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", required=True)
    ap.add_argument("--out", default="/tmp/voice_pitch_dan_own_channel.json")
    args = ap.parse_args()
    p = OUT / args.folder
    emb = np.load(p / "embeddings.npy")
    clips = json.loads((p / "clips.json").read_text())
    lab = AgglomerativeClustering(
        n_clusters=None, distance_threshold=0.55, metric="cosine",
        linkage="average").fit_predict(emb)
    sizes = collections.Counter(lab).most_common()
    name, major = {}, []
    for c, n in sizes:
        if n >= 5:
            nm = f"voice_{len(major)+1:02d}"
            name[c] = nm
            major.append(nm)
        else:
            name[c] = "noise"
    voice = [name[l] for l in lab]
    per = collections.defaultdict(list)
    all_rows = []
    for meta, v in zip(clips, voice):
        row = clip_pitch(meta["clip_path"])
        all_rows.append(row)
        if v != "noise":
            per[v].append(row)
    result = {
        "folder": args.folder,
        "cluster_sizes_top": [[int(c), int(n)] for c, n in sizes[:8]],
        "voices": {v: aggregate(per[v]) for v in major},
        "ALL_clips_pooled": aggregate(all_rows),
        "control_excerpted_dan_f0_median_hz": 116.5,
        "definitions": "same F0 method as measure_voice_pitch.py; "
                       "speaking pitch only, no fach claim; aggregates only",
    }
    Path(args.out).write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    print("wrote", args.out)


if __name__ == "__main__":
    main()
