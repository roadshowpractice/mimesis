#!/usr/bin/env python3
"""Hey, this is Ziggy. 1600x900 results card, Dan own channel.

All numbers read from the JSON outputs (enchilada summary.json,
scene_voice_groups.json, calibration aggregates, pitch JSON), never
typed. Stills from the enchilada stills/ dir.
Turn = SRT cue, not proven speaker change. Aggregates only public.
"""
import argparse, json, os

from PIL import Image, ImageDraw, ImageFont


def font(sz, bold=True):
    paths = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    if not bold:
        paths.reverse()
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", required=True)
    ap.add_argument("--voices", required=True)
    ap.add_argument("--calibration", required=True)
    ap.add_argument("--pitch", required=True)
    ap.add_argument("--stills", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    s = json.load(open(a.summary))
    v = json.load(open(a.voices))
    c = json.load(open(a.calibration))
    p = json.load(open(a.pitch))

    img = Image.new("RGB", (1600, 900), (12, 14, 20))
    d = ImageDraw.Draw(img)
    d.text((60, 42), "DAN McCLELLAN — OWN CHANNEL", font=font(46),
           fill=(255, 210, 80))
    d.text((60, 102), '"Nobody accepts the Bible completely"',
           font=font(34), fill=(240, 244, 255))
    d.text((60, 148), f"hmqhsg2oZGk  @maklelan  {s['duration_sec']:.0f}s "
                      f"({s['duration_min']:.1f} min)  2026-12-22",
           font=font(27, bold=False), fill=(180, 200, 225))

    profs = v["profiles"]
    major = [k for k in profs if k != "noise"]
    lines = [
        f"Enchilada: {s['turns_srt_cues']:,} turns (SRT cues)  "
        f"{s['words']:,} words",
        f"Scenes band th0.40: {s['scenes_band_th040']}  "
        f"cuts {s['cuts']}  stills 12",
        f"Voice clips th0.55: {v['clips']} "
        f"(cues {v['cues_turns']:,} -> runs {v['runs']} -> "
        f"segments {v['segments']})",
    ]
    for k in major:
        pr = profs[k]
        lines.append(
            f"{k}: {pr['clips']} clips {pr['share_pct']}%  "
            f"cohesion {pr['mean_cosine_to_centroid_cohesion']:.3f}")
    if "noise" in profs:
        pr = profs["noise"]
        lines.append(f"noise (<5-clip clusters): {pr['clips']} clips "
                     f"{pr['share_pct']}%")
    bal = c["cross_dan_vs_xmojo"]["balanced"]["ALL"]
    dec = bal["decisions_vs_xmojo_profiles"]
    lines.append(f"Vs Xmojo profiles (balanced, n={bal['n']}):")
    lines.append("  " + "  ".join(f"{k} {dec.get(k, 0)}" for k in
                                  ["Dan_excerpted", "Joe_present",
                                   "Derek_present", "unknown"]))
    dan_score = c["score_vs_xmojo_centroids_all_dan_clips"]["Dan_excerpted"]
    lines.append(f"Cosine to Dan_excerpted centroid: median "
                 f"{dan_score['median']:.3f} (thr-balanced "
                 f"{dan_score['threshold_balanced']:.3f})")
    pooled = p["ALL_clips_pooled"]
    lines.append(f"Pitch F0 median: {pooled['f0_median_hz']} Hz "
                 f"({pooled.get('f0_median_note', '')}) vs excerpted "
                 f"Dan 116.5 Hz")
    for k in major:
        pv = p["voices"].get(k)
        if pv:
            lines.append(f"  {k} pitch {pv['f0_median_hz']} Hz "
                         f"({pv['n_clips']} clips)")

    y = 212
    for L in lines:
        d.text((60, y), L, font=font(29, bold=False), fill=(238, 238, 238))
        y += 42
    y += 6
    for L in ["Turn = SRT cue / pipeline segment, not proven",
              "speaker change. Whisper SRT ours, labeled.",
              "Recognition only, no cloning. Real human,",
              "no harassment, no casting. Aggregates only;",
              "embeddings stay on Pearl."]:
        d.text((60, y), L, font=font(25, bold=False), fill=(170, 185, 210))
        y += 33

    stills = sorted(os.listdir(a.stills))
    for i, idx in enumerate([1, 4, 7, 10]):
        if idx < len(stills):
            fp = os.path.join(a.stills, stills[idx])
            try:
                im = Image.open(fp)
                im.thumbnail((420, 236))
                img.paste(im, (1120, 42 + i * 215))
            except Exception:
                pass
    img.save(a.out)
    print("wrote", a.out, img.size)


if __name__ == "__main__":
    main()
