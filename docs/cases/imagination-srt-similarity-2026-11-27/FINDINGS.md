# The Imagination Podcast — SRT similarity / voice / scene batch

Date: 2026-11-27. Scope: the 17 downloaded episodes, 3 randomly selected for
transcript comparison (seed `20261127`), plus the opening voice/scene probes.
This is a *findings* note, not a published result.

## Data and selection

- 17 videos downloaded (4.12 GB) from the 90-day watch capture.
- Random 3, seed `20261127`:

| id | words | duration | SRT |
|---|---|---|---|
| `KRRel9LgK0o` — Rebecca Barron | 14,793 | 91.3 min | 271,555 B |
| `JgTKNQ1921Y` — Remembering Madison | 20,357 | 128.9 min | 376,710 B |
| `ORbjnwP3tBc` — Kadaya, Waking Up | 23,066 | 157.8 min | 432,320 B |

SRTs: faster-whisper `base`, 300 s chunks, one process at a time.
Artifacts: `/home/perl/Desktop/agents/2026-11-27/perl/imagination_srt/`.

## Similarity (text only)

| pair | word Jaccard | cosine | 3-gram J | 5-gram J | contained 5 |
|---|---|---|---|---|---|
| JgTKN × KRRel | 0.2894 | 0.9310 | 0.0328 | **0.0013** | 0.0030 |
| JgTKN × ORbjn | 0.2913 | 0.9069 | 0.0324 | **0.0013** | 0.0028 |
| KRRel × ORbjn | 0.2607 | 0.9481 | 0.0297 | **0.0013** | 0.0034 |

**Read:** vocabulary overlap is moderate (religious/survivor/politics words),
but ordered 5-word overlap is essentially nil (0.1%). The three transcripts are
**not near-duplicate scripts**. The only repeated ordered phrases are the host
formula and generic dialogue, e.g.:

- “welcome to the imagination i’m your host emma and”
- “i think a lot of”, “one of the things that”, “so i just wanted to”

Report: `/home/perl/Desktop/agents/2026-11-27/perl/imagination_srt/similarity/report.md`
(+ `similarity.json`).

## Opening prayer vs her introduction (ORbjn)

| segment | range | words | F0 median | centroid | rate |
|---|---|---|---|---|---|
| prayer | 0:00–0:54.4 | 165 | 219.2 Hz | 1454 Hz | 268 wpm |
| host preamble | 0:56.6–1:34.2 | 76 | 207.8 Hz | 1478 Hz | 170 wpm |
| guest intro | 1:34.2–6:15.6 | 697 | 200.0 Hz | 1311 Hz | 208 wpm |
| guest | 6:15.6–10:00 | 550 | 207.8 Hz | 1453 Hz | 232 wpm |

- The prayer is the **Ephesians 6 “armor of God”** prayer, ending “amen.”
- Prayer vs introduction: word Jaccard **0.0796**, shared 5-grams **0** — not a
  reuse of the prayer text.
- `t/50-voice-range.t` defines the host core as **F0 200 ± 10 Hz**, centroid
  **1311 ± 300 Hz**. The preamble passes; the prayer is outside the F0 core
  (219.2) — a candidate different register/speaker. The guest is **not**
  separated by these features.

## Scene splitter (alternating speakers)

`bin/interview_scene_split.py`: acoustic front end + two-state Viterbi with
`p_switch = hop/mean_turn` (0.6 s hop, 12 s mean turn → 0.05). Scenes are
contiguous, non-overlapping, and strictly alternate A/B; short scenes are
absorbed.

- ORbjn 10-min opening → **3 scenes** (0–63.9, 63.9–373.5, 373.5–600 s), A-B-A.
- ORbjn 600–1200 s body → **5 scenes**, A-B-A-B-A.
- Separation is weak (silhouette **0.10**, Fisher 0.53); labels A/B are
  **structural, not identity**. Long turns (one 492 s) are real in this audio.

## Tools, environment, tests

- New tools: `bin/voice_range.py`, `bin/interview_scene_split.py`,
  `bin/srt_similarity.py`, `bin/interview_characteristics.py`;
  `lib/mimesis/speakers.py` + `bin/speaker_scenes.py` as the generic front end.
- Env: mimesis venv Python 3.10.22, numpy 1.24.4, scipy 1.13.1,
  matplotlib 3.8.4, ffmpeg 8.0.1; setup/check `bin/setup_audio_tools.sh`.
- Tests: `t/50-voice-range.t` 3/3 + `t/55-interview-scenes.t` 7/7 = **10/10**.
- Commits: `af0d238` (reusable tools/tests), `9d47133` (environment/explainer).

## Limits

- Acoustic clusters are weak here (silhouette 0.10); A/B ≠ person.
- No overlapping-speech separation; music/compression/room shift features.
- F0 is a range probe, not a biometric; “different register” ≠ different speaker.
- Transcript similarity is lexical/ordered-phrase only; no semantic judgment.
- The 3-video sample is small and all from one host; not a corpus result.

## Bottom line

The episodes are **not templated copies**: only the host preamble/guest-intro
framework recurs. The opening prayer is a standard Ephesians prayer, textually
unrelated to the generated guest biography; its F0 sits above the host’s core,
so it is a *candidate* different delivery/voice, not a proven one.

— Groot
