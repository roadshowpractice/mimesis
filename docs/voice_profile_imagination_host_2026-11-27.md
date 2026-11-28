# Machine voice profile — Imagination Podcast host (Emma)

What “that voice” looks like **to a machine**, not a human description. The
reference is Emma’s host segments in `ORbjnwP3tBc`; the opening prayer is the
candidate different voice/register. No speaker ID, no model, no names inferred
from the audio.

Source media: `youtube__ORbjnwP3tBc.mp4`
sha256 `ee87760ad32a0fe7ba649b2b6b5fb6024d98d3fed2aa45761e33207f1fac2619`

## Fingerprint (machine features)

| segment | range (s) | speech | F0 median | F0 p10–p90 | centroid | rate | speech density |
|---|---|---|---|---|---|---|---|
| **host preamble** | 56.6–94.2 | 26.82 s | **207.8 Hz** | 166.7–313.7 | 1478 Hz | 170 wpm | 71% |
| **host introduction (bio)** | 94.2–375.6 | 200.61 s | **200.0 Hz** | 163.3–326.5 | 1311 Hz | 208 wpm | 71% |
| **opening prayer** (candidate) | 0–54.4 | 36.99 s | **219.2 Hz** | 173.9–320.0 | 1454 Hz | 268 wpm | 68% |
| **guest** (diagnostic) | 375.6–600 | 142.45 s | **207.8 Hz** | 170.2–347.8 | 1453 Hz | 232 wpm | 64% |

The **host core** used by `t/50-voice-range.t` is deliberately narrow:

- F0 median **200 Hz ± 10 Hz** (190–210)
- spectral centroid **1311 Hz ± 300 Hz**
- held-out host preamble passes both; the prayer passes centroid but **fails F0**
  (219.2, outside the core), so the machine flags it as a different register or
  speaker.

## What the machine keys on

1. **Pitch band** — median F0 and p10–p90. Host: ~200 Hz with a wide expressive
   range (~163–326 Hz); a high median (~219 Hz) plus faster delivery is the
   main separator for the prayer.
2. **Timbre brightness** — spectral centroid. Host 1311–1478 Hz; prayer 1454 Hz;
   not a separator here (all inside the ±300 Hz band).
3. **Speech rate** — 170–208 wpm host; 268 wpm prayer; ~232 wpm guest. The
   prayer is markedly faster, which is what a machine notices before identity.
4. **Speech density** — ~71% of each host segment is voiced; prayer 68%, guest
   64%. Not a separator.
5. **Energy/timbre vector** — 13-D mean MFCC (content-sensitive, not an embedding):
   - host intro: `[-16.65, 1.59, -3.14, -1.68, -3.69, -2.64, -3.62, -1.22, -1.04, -1.11, -0.76, -1.07, -0.03]`
   - host preamble: `[-15.51, 1.66, -4.17, -1.57, -3.51, -2.37, -4.06, -0.89, -1.11, -1.28, -0.86, -1.29, 0.12]`
   - prayer: `[-16.89, 0.35, -2.86, -1.29, -3.67, -2.05, -3.75, -1.68, -1.34, -0.96, -0.46, -2.33, 1.02]`

## Machine-readable block

```yaml
voice_profile:
  label: imagination_host_emma
  reference_ranges_s:
    preamble: [56.6, 94.2]
    introduction: [94.2, 375.6]
  f0:
    median_hz: 200.0
    core_hz: [190.0, 210.0]
    p10_p90_hz: [163.3, 326.5]
  centroid_hz: 1311.3
  centroid_tolerance_hz: 300.0
  speech_rate_wpm: 208
  speech_density: 0.71
  flags:
    prayer_f0_outside_core: true   # 219.2 Hz
    prayer_rate_above_host: true    # 268 vs 208 wpm
    guest_not_separated_by_f0: true # 207.8 Hz, inside core
```

## What this does and does not mean

- **Does:** separate a high, fast delivery (prayer) from Emma’s normal host
  register; confirm a held-out host segment sits inside her core; give a
  reproducible threshold for future range probes.
- **Does not:** identify a person, prove “same” or “different” speaker, infer
  gender/age/emotion/intent, or survive a change of microphone, compression or
  background music. F0 is a range probe, not an embedding. The guest is **not**
  separated from the host by these features.

## Reproduce

    cd /home/perl/repos/mimesis
    prove -l t/50-voice-range.t          # 3/3 PASS on 2026-11-27
    bin/voice_range.py --audio <video> \
      --range host_intro=94.2:375.6 --range host_preamble=56.6:94.2 \
      --range prayer=0:54.4 --range guest=375.6:600

Test: `t/50-voice-range.t` sha256 `e0ef1f699cf16faf860f55df619fc152aa0f4473d43a153c8aa53eb8f8cd421b`
Helper: `bin/voice_range.py` sha256 `e750171bedbc14cb274c0d6b6dd86c0de63e374d98f88f462856537095639bbf`
Analysis JSON: `prayer_intro_compare.json` sha256 `81c3ad74d2efc7e951d3b4d0c97f19f9804e1be798c9642a975869ec16e15c04`

— Groot
