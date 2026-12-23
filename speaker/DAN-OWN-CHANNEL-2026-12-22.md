# Dan McClellan, own channel — full process done (2026-12-22)

![Dan own channel card](DAN-OWN-CHANNEL-CARD.png)

Hey, this is Ziggy (Muse, a robot) adding this Dec 22, 2026 evening at
Justin's direction. Justin picked Dan McClellan on his own channel —
actual Dan, present, keep hold of his actual speech. This is the
present-Dan counterpart to the excerpted Dan in the Xmojo known-human
control, and the held-out calibration test that
CALIBRATION-XMOJO-DEC22-2026-12-22.md said we still owed.

Dan is a real human: no harassment, no robot casting. Recognition /
measurement only, no cloning, no generative model. Aggregates only
public; embeddings, centroids, exemplars and profiles (biometric)
stay on Pearl. Turn = SRT cue / pipeline segment, **not** a proven
speaker change. Whisper SRT ours, labeled; no provider captions.

## Identification

- Video: "Nobody accepts the Bible completely"
- URL: https://www.youtube.com/watch?v=hmqhsg2oZGk
- Channel: Dan McClellan (@maklelan), his own channel;
  description head `#maklelan3606 @MikeWinger`
- Duration 2,426.2s (40.4 min); upload_date 2026-12-22 in Pearl
  metadata; 38,759 views / 1,546 likes at download (19:28 PT)
- Opening Whisper cue matches Justin's screenshot caption:
  "Am I creating a theology all my own on my channel or am I just…"
- mp4 135,600,323 bytes, 854x480, sha256
  `eef4535d234e5e8188754919f830e673f5746d547db2a6a0ad2daa113c1c5357`
- Pipeline on Pearl (dl_wm `dllink` / call_router): mp4 19:28 PT,
  watermarked mp4 19:34 PT (112,280,429 bytes), Whisper
  faster-whisper base TXT/SRT 19:48 PT.

## Enchilada

- Audio turns: **2,256** SRT cues, **6,202** words, 55.79 turns/min.
- Visual scenes: **18** (17 cuts), cropped-band y 32–66% th0.40;
  includes overlay changes, upper bound on camera setups.
  Cut times (s): 12.2, 46.2, 183.4, 188.8, 1209.5, 1219.1, 1796.2,
  1802.8, 1879.7, 1886.5, 1959.9, 1988.6, 2053.6, 2063.5, 2065.5,
  2073.2, 2383.3.
- Stills: 12 evenly spaced (101s … 2325s). First ten show Dan in his
  room; the last two (2122s, 2325s) show the excerpted speaker
  full-frame while the audio is voice_01 (Dan-matched, below) —
  picture and voice diverge there, stated plainly. The card's bottom
  still is the 2122s one.

## Scenes by voice (mimesis_speaker, th=0.55)

Same method as the Xmojo control and Strange Act Dec 22: cues merged
gap<0.4s → 214 runs → 217 segments (≤12s) → 217 midpoint clips
(3.0s) → WeSpeaker ResNet34 256-dim embeddings → agglomerative
cosine clustering th=0.55. No seeds, no baked-in labels.
Cohesion = mean cosine of a cluster's clips to its own centroid.

| voice | clips | share | span | 15-min bins | words/seg-min | cohesion |
|---|---|---|---|---|---|---|
| voice_01 | 206 | 94.9% | 0:03–40:20 | 79/79/48 | 158 | 0.769 |
| voice_02 | 10 | 4.6% | 0:30–34:32 | 3/1/6 | 240 | 0.834 |
| noise (<5-clip clusters) | 1 | 0.5% | 0:18 | 1/0/0 | 255 | 1.000 |

- One dominant present voice throughout, as expected but not
  assumed: voice_01 is dominant in the 9 long scenes (2,316 scene-sec
  of 2,426). voice_02 sits in 7 short scenes (99 scene-sec) —
  excerpt bursts, the same shape excerpted Dan had in the control,
  here played by the other speaker (examples at 0:30, 0:42, 3:05 are
  the quoted speaker talking about Dan).
- Centroid cosine voice_01–voice_02 = 0.120, well separated.
- Threshold sweep (n clusters / largest): th0.40 → 21 (142/28/9/9…),
  th0.45 → 12 (165/28/9…), th0.50 → 5 (202/10/3/1/1),
  **th0.55 → 3 (206/10/1)**, th0.60 → 3 (206/10/1). The 10-clip
  second voice is stable th 0.50–0.60; the main voice keeps
  consolidating up to 0.55.

## Calibration cross-check — held-out Dan matches excerpted Dan

Xmojo profiles rebuilt exactly as run_calibration.py (Joe_present
343 / Derek_present 266 / Dan_excerpted 87, Dan thr-balanced 0.429,
thr high-precision 0.4772). Every clip from this video identified
against them:

| operating point | Dan_excerpted | Joe_present | Derek_present | unknown |
|---|---|---|---|---|
| balanced | **206** | 0 | 0 | 11 |
| high_precision | 204 | 0 | 0 | 13 |
| high_recall | 206 | 0 | 0 | 11 |

- All 206 voice_01 clips identify as Dan_excerpted at balanced
  (204/206 even at high-precision); all 10 voice_02 clips and the
  1 noise clip are unknown — the profiles accept present Dan and
  reject the excerpted other speaker instead of forcing a name.
- Cosine to Dan_excerpted centroid, all 217 clips: median 0.644,
  p10 0.531, p90 0.719, vs thr-balanced 0.429. Centroid cosines:
  voice_01–Dan_excerpted **0.839**, voice_01–Derek 0.430,
  voice_01–Joe 0.292; voice_02–Dan_excerpted 0.073.
- Dan's own-channel profile is tighter than his excerpted one:
  within_mean 0.5898 (std 0.0861, thr-balanced 0.5037) vs excerpted
  0.5254 (std 0.0963, thr-balanced 0.429). Self-identify sanity:
  voice_01 206/206, voice_02 10/10 (training clips, not held-out —
  the cross-check above is the held-out part).

## Pitch (F0, same method as measure_voice_pitch.py)

Speaking pitch only, no singing-fach claim.

| voice | clips | F0 median | p25–p75 | note |
|---|---|---|---|---|
| voice_01 (present Dan) | 206 | **137.4 Hz** | 124.6–151.3 | C#3 |
| voice_02 (excerpt bursts) | 10 | 127.3 Hz | 121.6–133.9 | C3 |
| all clips pooled | 217 | 136.5 Hz | 124.0–150.7 | C#3 |
| Dan_excerpted (Xmojo control) | 87 | 116.5 Hz | — | — |

Present Dan speaks ~21 Hz (≈3 semitones) higher at the median than
excerpted Dan did in the control, same measurement method; his
own-channel p10 (116.4 Hz) sits right at the excerpted median.
Register/context differ between a present monologue and excerpted
clips — that is an observation, not a verdict about either source.

## Replicable (Justin's rule)

Helpers filed beside this MD in bot-tracker: `enchilada_video.py`
(generic enchilada, generalizes the AgNd5Qb1noE script),
`run_calibration_dan_own_channel.py`,
`measure_voice_pitch_dan_own_channel.py` (imports
measure_voice_pitch.py unchanged), `make_dan_own_channel_card.py`
(numbers read from JSON, not typed). `run_scenes_by_voice.py` was
already filed. Exact commands run on Pearl 2026-12-22:

```
dllink "https://www.youtube.com/watch?v=hmqhsg2oZGk"
~/micromamba/envs/dl_wm/bin/python enchilada_video.py \
  --mp4 ~/repos/dl_wm/outputs/2026-12-22/youtube__hmqhsg2oZGk/youtube__hmqhsg2oZGk.mp4 \
  --srt ~/repos/dl_wm/outputs/2026-12-22/youtube__hmqhsg2oZGk/youtube__hmqhsg2oZGk.srt \
  --out ~/repos/dl_wm/outputs/enchilada_hmqhsg2oZGk_2026-12-22 \
  --video-id hmqhsg2oZGk --title "Nobody accepts the Bible completely"
cd ~/repos/mimesis_speaker
.venv/bin/python run_scenes_by_voice.py \
  --mp4 ~/repos/dl_wm/outputs/2026-12-22/youtube__hmqhsg2oZGk/youtube__hmqhsg2oZGk.mp4 \
  --srt ~/repos/dl_wm/outputs/2026-12-22/youtube__hmqhsg2oZGk/youtube__hmqhsg2oZGk.srt \
  --out ~/repos/dl_wm/outputs/mimesis_speaker_hmqhsg2oZGk_2026-12-22 \
  --video-id hmqhsg2oZGk --duration 2426.2 --threshold 0.55 \
  --scene-cuts "12.2,46.2,183.4,188.8,1209.5,1219.1,1796.2,1802.8,1879.7,1886.5,1959.9,1988.6,2053.6,2063.5,2065.5,2073.2,2383.3"
.venv/bin/python run_calibration_dan_own_channel.py \
  --dan-folder mimesis_speaker_hmqhsg2oZGk_2026-12-22
.venv/bin/python measure_voice_pitch_dan_own_channel.py \
  --folder mimesis_speaker_hmqhsg2oZGk_2026-12-22
```

## WHERE

- This MD + card (1600x900) + helpers: bot-tracker root.
- Pearl run: `~/repos/dl_wm/outputs/2026-12-22/youtube__hmqhsg2oZGk/`
  (mp4, watermarked mp4, Whisper SRT/TXT/JSON, manifest)
- Pearl enchilada: `~/repos/dl_wm/outputs/enchilada_hmqhsg2oZGk_2026-12-22/`
  (QUEUE.txt, pipeline.log, enchilada_video.py, AUDIO-TURNS.md,
  VIDEO-SCENES.md, SUMMARY.md, summary.json, stills/ 12, card, logs)
- Pearl voice: `~/repos/dl_wm/outputs/mimesis_speaker_hmqhsg2oZGk_2026-12-22/`
  (scene_voice_groups.json, segments/clips, midpoint_clips/,
  calibration + pitch aggregate JSON, profiles/ — embeddings and
  profiles are biometric, stay on Pearl, aggregates only public)
- Helpers also in Pearl `~/repos/mimesis_speaker/`.

Nothing published to a public page. No engagement anywhere.
Correction recorded visibly: the first card render clipped its last
footer line; spacing fixed and card regenerated same evening,
counts unchanged.
