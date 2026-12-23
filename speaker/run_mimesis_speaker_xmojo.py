#!/usr/bin/env python3
"""Run Grok's mimesis_speaker package on the Xmojo known-human control.

Provenance: video xpcwX-84EP0 picked by Justin Dec 21 2026 before any SRT.
People depicted are real humans, not to be harassed, no robot casting.
Joe (ExmoJoe) + Derek Lambert present; Dan McClellan excerpted, not present.
SRT is Whisper-ours, labeled. Turns = SRT cues, not proven speaker changes.

Method (package design): timed segments -> midpoint clips -> WeSpeaker
embeddings -> agglomerative clustering (cosine, threshold sweep).
Segments here: SRT cues merged across gaps <0.4s into runs, runs split
into <=12s pieces (>=4s kept), 3.0s midpoint window per piece.
Seed windows (known speaker, from transcript) label clusters afterwards;
seeds are NOT used in clustering.
"""
from __future__ import annotations
import json, re, subprocess, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "/home/perl/repos/mimesis_speaker")
from mimesis_speaker import extract_midpoint_clips, compute_embeddings, build_speaker_inventory
import numpy as np

SRC = Path("/home/perl/repos/dl_wm/outputs/2026-12-21/youtube__xpcwX-84EP0")
MP4 = SRC / "youtube__xpcwX-84EP0.mp4"
SRT = SRC / "youtube__xpcwX-84EP0.srt"
OUT = Path("/home/perl/repos/dl_wm/outputs/mimesis_speaker_xpcwX-84EP0_2026-12-22")
OUT.mkdir(parents=True, exist_ok=True)
WAV = OUT / "xpcwX-84EP0_16k_mono.wav"

def parse_srt(p):
    segs = []
    for b in re.split(r"\n\n+", p.read_text().strip()):
        m = re.search(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", b)
        if not m:
            continue
        g = list(map(int, m.groups()))
        s = g[0]*3600+g[1]*60+g[2]+g[3]/1000
        e = g[4]*3600+g[5]*60+g[6]+g[7]/1000
        segs.append({"start": s, "end": e, "text": " ".join(b.splitlines()[2:])})
    return segs

def make_segments(cues):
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
            pieces.append((t, t+12.0)); t += 12.0
        if end - t >= 4.0:
            pieces.append((t, end))
        elif pieces and end - pieces[-1][0] <= 16.0 and pieces[-1][1] == t:
            pieces[-1] = (pieces[-1][0], end)
    segs = []
    for s, e in pieces:
        text = " ".join(c["text"] for c in cues if s <= c["start"] < e)
        segs.append({"start": round(s,2), "end": round(e,2),
                     "source": "xpcwX-84EP0", "text": text[:300]})
    return runs, segs

# Known-speaker seed windows (seconds), from transcript anchors.
SEEDS = {
    "Joe_present": [(2,13),(60,88)],                      # opening; self-intro "X Mo Joe, alias Joe Rollins"
    "Derek_present": [(13,21),(47,56),(1301,1316),(730,770)],  # MythVision welcome; "Dan's a good guy... Joe"; queueing clips; Deutero-Isaiah explainer addressing Joe
    "Dan_excerpted": [(1323,1420),(3303,3360),(3399,3430)],  # "I'm Dan McClellan" x2 + 19th-century clip
}

def main():
    if not WAV.exists():
        print("extracting wav...", flush=True)
        subprocess.run(["ffmpeg","-y","-i",str(MP4),"-ac","1","-ar","16000",
                        "-acodec","pcm_s16le",str(WAV)], check=True,
                       capture_output=True)
    cues = parse_srt(SRT)
    runs, segs = make_segments(cues)
    print(f"cues={len(cues)} runs={len(runs)} segments={len(segs)}", flush=True)
    (OUT/"segments.json").write_text(json.dumps(segs, indent=1))

    clips = extract_midpoint_clips(segs, audio_path=WAV, window_sec=3.0,
                                   output_dir=OUT/"midpoint_clips")
    print(f"clips={len(clips)}", flush=True)
    embedded = compute_embeddings(clips, model_name="wespeaker-resnet34", device="cpu")
    ok = [c for c in embedded if "embedding" in c]
    print(f"embedded={len(ok)} dim={ok[0]['embedding_dim'] if ok else 0}", flush=True)
    np.save(OUT/"embeddings.npy", np.stack([c["embedding"] for c in ok]))
    (OUT/"clips.json").write_text(json.dumps(
        [{k:v for k,v in c.items() if k not in ("embedding","embedding_raw")}
         for c in ok], indent=1, default=str))

    # Seed embeddings (labeling only, after clustering)
    seed_segs = []
    for who, wins in SEEDS.items():
        for s,e in wins:
            t = s
            while e - t >= 4.0:
                seed_segs.append({"start":float(t),"end":float(min(t+8,e)),
                                  "source":who,"text":who})
                t += 8
    seed_clips = extract_midpoint_clips(seed_segs, audio_path=WAV, window_sec=3.0,
                                        output_dir=OUT/"seed_clips")
    seed_emb = compute_embeddings(seed_clips, model_name="wespeaker-resnet34", device="cpu")
    seed_cent = {}
    for who in SEEDS:
        vs = [c["embedding"] for c in seed_emb if c["source"]==who and "embedding" in c]
        cent = np.mean(vs, axis=0); seed_cent[who] = cent/np.linalg.norm(cent)
        print(f"seed {who}: {len(vs)} clips", flush=True)
    # seed-vs-seed cosine (sanity: are the three voices separable at all?)
    names = list(seed_cent)
    seed_cos = {f"{a} vs {b}": round(float(seed_cent[a]@seed_cent[b]),3)
                for i,a in enumerate(names) for b in names[i+1:]}
    print("seed cosines:", seed_cos, flush=True)

    results = {"cues":len(cues),"runs":len(runs),"segments":len(segs),
               "clips":len(ok),"seed_cosines":seed_cos,"sweep":{}}
    for th in [0.30,0.35,0.40,0.45,0.50,0.55,0.60]:
        inv = build_speaker_inventory(ok, distance_threshold=th)
        sizes = sorted((v["n_clips"] for v in inv["speakers"].values()), reverse=True)
        results["sweep"][str(th)] = {"n_speakers":inv["n_speakers"],"sizes":sizes}
        print(f"th={th}: n={inv['n_speakers']} sizes={sizes}", flush=True)

    # Main inventory at README threshold 0.40 + also 0.50 for comparison
    for th in [0.40, 0.50]:
        inv = build_speaker_inventory(ok, distance_threshold=th)
        clusters = []
        for spk, info in inv["speakers"].items():
            idx = info["clip_ids"]
            times = sorted(ok[i]["midpoint"] for i in idx)
            bins = Counter(int(t//900) for t in times)
            cos = {who: round(float(info["centroid"]@seed_cent[who]),3) for who in names}
            label = max(cos, key=cos.get)
            clusters.append({
                "spk":spk,"n_clips":info["n_clips"],
                "share_pct":round(100*info["n_clips"]/len(ok),1),
                "first_sec":round(times[0]),"last_sec":round(times[-1]),
                "bins_15min":{str(k):bins[k] for k in sorted(bins)},
                "seed_cosine":cos,"nearest_seed":label,
                "examples":[{"midpoint":round(ok[i]["midpoint"]),
                             "text":ok[i]["text"][:140]} for i in idx[:3]],
            })
        results[f"clusters_th{th}"] = clusters
        print(f"\n== th={th}")
        for c in clusters:
            print(c["spk"], c["n_clips"], c["share_pct"],"%",
                  f"{c['first_sec']//60}:{c['first_sec']%60:02d}-{c['last_sec']//60}:{c['last_sec']%60:02d}",
                  c["seed_cosine"], "->", c["nearest_seed"])
    (OUT/"results.json").write_text(json.dumps(results, indent=1))
    print("\nwrote", OUT/"results.json")

if __name__ == "__main__":
    main()
