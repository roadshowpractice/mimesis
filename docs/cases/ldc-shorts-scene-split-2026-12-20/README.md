# LatterDayChad Shorts scene_split + dHash — 2026-12-20

Merrill direction 2026-12-20: "Run the Memesis tool on LDC."
Pilot (shortest Short, 20260804_2NQk5iSIjeY, 15 s) passed with 1 scene, then the
resume-safe batch ran over all 101 Shorts and finished 2026-12-20 19:19:50 PST.

## Where things live (media not in git)

- Inputs: `/srv/agents/projects/mimesis/inputs/2026-12-13_latterdaychad-shorts/shorts/` (101 mp4s)
- Batch output: `/srv/agents/projects/mimesis/work/ldc-shorts/` — one folder per Short
  (clips/, screenshots/, segments.json)
- Batch log: `/srv/agents/swap/2026-12-20/ldc-scene-split.log`
- Launch script: `/srv/agents/swap/2026-12-20/run_ldc_scene_split.sh`
  (dl_wm `bin/scene_split.py` under the frobnitz venv, launched from inside ~/repos/dl_wm)
- dHash output: `/srv/agents/projects/mimesis/work/ldc-shorts-dhash/`
  (groups.json, SUMMARY.md, index.html, per-group contact sheets, summary.json,
  canvas_largest_groups.jpg)
- dHash band-crop sensitivity run: `/srv/agents/projects/mimesis/work/ldc-shorts-dhash-band/`

Git gets this README, summary.json, and the canvas only — no clips or screenshots.

## Counts (exactly what they count)

- 101/101 Shorts have segments.json.
- 196 scenes total = segment entries across the 101 segments.json files.
- 199 screenshots = raw sub-frames (3 more than scenes; some scenes have 2 sub-frames).
- 86 of 101 Shorts are single-scene. Most scenes in one Short: 14
  (20261201_-sAy32SUMyM), then 13 (20261101_ct4s62EsmJs), 12, 12, 10.
- Scene-count distribution (scenes: Shorts): 1:86, 2:3, 3:1, 5:2, 6:1, 8:3, 10:1, 12:2, 13:1, 14:1.

## dHash grouping (their group_by_dhash.py, threshold 5)

Primary run, whole frame (`--crop none`), over all 199 scene screenshots together:
199 images -> 192 groups; largest group = 2; 7 pairs; 185 singletons.

The 7 pairs (canvas_largest_groups.jpg, inspected):
- G1 20260802_11Vm2Xl0S6Q clip_08/clip_10 — same Hamblin text-and-face panel, caption word changes.
- G2/G3 20261029_IkSHd4wEhTs clip_01/clip_03 and clip_08/clip_09 — same "Jehovah" panel
  layout with Chad inset, caption changes.
- G4 20261101_ct4s62EsmJs clip_08/clip_10 — same ex-Satanist interview shot, caption changes.
- G5 20261201_-sAy32SUMyM clip_05/clip_06 — same "Gnostic Mandela Effect" Alma 13:9 panel.
- G6/G7 cross-Short: 20261201_-sAy32SUMyM clip_08 with 20261201_VPpMInjyx6M clip_03, and
  clip_10 with clip_01 — same "Gnostic Mandela Effect" template panels in two Shorts.

Sensitivity run, center band (`--crop band`), same threshold:
199 images -> 185 groups; largest = 4, then 3, nine pairs, 174 singletons.

## Limits

- dHash at threshold 5 groups near-identical frames only; caption/text changes break
  matches, so most screenshots (185/199 whole-frame) are singletons. That is a statement
  about frame similarity at this threshold, not about whether content, people, or
  templates repeat — the sample frames visibly reuse templates (e.g. the red-bordered
  "Latter-Day Chad" panels) that dHash does not cluster at threshold 5.
- A pair is frame similarity, not proof of same person, same source, or reuse.
- Scene counts are scene_split.py's segment entries, not a human scene judgment.
