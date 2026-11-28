# Audio/interview tools for people with a math/physics background

You know Fourier transforms, vectors, least squares and Markov chains. This note
maps those ideas onto the digital-audio tools in `mimesis/bin/` without assuming
any audio-engineering background.

The short version: **audio is a sampled scalar signal; a “voice” is a trajectory
of short-time spectral statistics; two voices are two clusters; an interview is a
two-state alternating process; a transcript comparison is set/vector similarity.**

## 1. What the tools answer

| tool | question | output |
|---|---|---|
| `bin/voice_range.py` | what are F0 / spectral centroid / energy in these time ranges? | JSON stats |
| `bin/speaker_scenes.py` | generic acoustic diarization: how separable are the two voices, where are the turns? | segments, report, timeline, optional clips |
| `bin/interview_scene_split.py` | split an interview into **alternating** A/B scenes, using an expected turn length | contiguous non-overlapping scenes, report, optional clips |
| `bin/interview_characteristics.py` | per-speaker talk time, turns, pauses, pitch, words/min, question rate | report/JSON |
| `bin/srt_similarity.py` | how similar are two or more transcripts? | Jaccard/cosine/n-gram report |
| `t/50-voice-range.t`, `t/55-interview-scenes.t` | executable contracts for the voice range and scene structure | TAP pass/fail |

`interview_characteristics.py` uses scipy for its clustering/DCT step; the other
audio tools listed here are numpy + ffmpeg only.

## 2. Audio as a sampled signal

A mono recording is a sequence

    x[n] = amplitude at time t_n = n / f_s,   n = 0, 1, ..., N-1

with `f_s = 16 000 Hz` here. By Nyquist, that represents frequencies up to 8 kHz,
which covers speech. Amplitudes are normalized to roughly `[-1, 1]`; an `int16`
PCM sample is divided by 32768.

Three operations turn `x` into something statistically useful:

1. **Pre-emphasis** `x'[n] = x[n] - 0.97 x[n-1]` — a first-order high-pass that
   flattens the speech spectrum (speech has more energy at low frequencies).
2. **Framing** — cut `x'` into 25 ms windows (400 samples) every 10 ms (160
   samples). Adjacent frames overlap; speech is only approximately stationary on
   this scale.
3. **Windowing** — multiply each frame by a Hamming window to reduce spectral
   leakage from the abrupt frame edges.

A frame is a vector in `R^400`. The rest of the pipeline is linear algebra and
statistics on a sequence of such vectors.

## 3. Spectrum and spectral centroid

For a frame `y` of length 400, compute the DFT (implemented as an FFT with
`N_fft = 512` zero-padding):

    Y[k] = sum_{n=0}^{N_fft-1} y[n] exp(-2*pi*i*k*n/N_fft),   k = 0..N_fft/2

The power spectrum is `|Y[k]|^2`, indexed by frequency
`f_k = k f_s / N_fft` (31.25 Hz spacing here).

A cheap scalar summary is the **spectral centroid**

    C = sum_k f_k |Y[k]|^2 / sum_k |Y[k]|^2

i.e. the first moment of the power spectrum. It is a crude “brightness” coordinate:
higher for fricatives/breath, lower for vowels and low male voices. It is **not**
a speaker identity.

## 4. MFCCs: a compressed spectral fingerprint

Mel-frequency cepstral coefficients are the standard low-dimensional summary:

1. Warp the frequency axis to the **mel scale**
   `m(f) = 2595 log10(1 + f/700)`, which is approximately linear below 1 kHz and
   logarithmic above.
2. Build 26 triangular filters on the mel axis and integrate the power spectrum
   in each band: `E_j = sum_k H_j[k] |Y[k]|^2`.
3. Take logs: `L_j = log(E_j + eps)`.
4. Apply a DCT-II across the 26 log-band energies and keep the first 13
   coefficients:

       c[m] = sum_j L_j cos(pi*m*(j+0.5)/26)

`c[0]` is overall log energy; `c[1..12]` describe the spectral envelope (vocal
tract shape). MFCCs decorrelate the log-band vector and compress it to ~13
numbers.

Important: MFCCs encode **both speaker and phoneme**. Frame-level MFCCs follow
what is being said more than who is saying it. That is why the diarizers average
MFCCs over 1–1.2 s windows.

## 5. Pitch (F0) by autocorrelation

For a voiced frame, the waveform is approximately periodic. The autocorrelation

    r[tau] = sum_n y[n] y[n+tau]

has a peak at the period `tau*`, so `F0 ≈ f_s / tau*`. The range-probe tools search `tau` for 80–400 Hz (lags 40–200 at 16 kHz); the
generic diarizer uses 70–320 Hz. They normalize by `r[0]` and accept a peak only
if its normalized height exceeds ~0.3. Unvoiced frames get `NaN`.

Pitch is prosody, not identity: the same person can move F0 by an octave between
a prayer voice and an interview voice.

## 6. Voice activity detection (VAD)

`mimesis/speakers.py` uses log frame energy

    e[n] = log( (1/400) sum y[n]^2 + eps )

and a hysteresis threshold relative to the recording’s 10th/90th percentiles:
`hi = floor + 0.40*(top-floor)`, `lo = floor + 0.20*(top-floor)`. It turns on
above `hi`, off below `lo`, then removes runs shorter than 200 ms and fills gaps
shorter than 200 ms. A zero-crossing-rate cap rejects some non-speech.

This is a scalar threshold on a noisy energy process; it is not a speech
recognizer.

## 7. Features per analysis window

The generic diarizer (`lib/mimesis/speakers.py`) uses 1.2 s windows every 0.6 s,
keeps windows with ≥50% speech, and forms a feature vector:

    [ mean(c1..c12), mean cepstral spread, median F0, voiced fraction,
      mean log energy, mean ZCR ]

(17 dimensions). The exploratory `interview_characteristics.py` uses 1 s windows
and `[mean 13 MFCCs, median centroid, mean RMS, median F0]`.

Each feature is standardized (subtract mean, divide by std) before clustering, so
the Euclidean geometry is not dominated by units.

## 8. Two voices = two clusters

Given feature vectors `x_1, ..., x_n` in `R^d`, k-means minimizes

    J = sum_i || x_i - mu_{c_i} ||^2

over labels `c_i ∈ {1,2}` and centroids `mu_1, mu_2`. The implementation uses
k-means++ seeding and a fixed seed for reproducibility. Labels are **arbitrary**:
“A” and “B” are not “host” and “guest”.

To ask whether the split is real, the generic diarizer reports:

- **silhouette** `s_i = (b_i - a_i) / max(a_i, b_i)`, where `a_i` is the mean
  distance to own-cluster points and `b_i` to the nearest other cluster. Near 0
  means the clusters overlap; >0.2 is visibly separated.
- **between/within** centroid distance vs mean within scatter; **Fisher ratio**
  `between^2 / within^2`.
- **permutation p-values** for median pitch and energy differences.

On the AI-podcast opening used here, silhouette is about **0.10** and the pitch/
energy permutation `p` is 0.0002. Translation: the clusters differ statistically,
but the geometry is weak; do not treat A/B as persons.

## 9. Alternating scenes: a two-state HMM

For an interview we add a prior the generic diarizer lacks: the two voices
alternate. Model the window label `S_t ∈ {A,B}` as a Markov chain with

    P(S_t != S_{t-1}) = p_switch,   P(S_t = S_{t-1}) = 1 - p_switch

and set `p_switch = hop / mean_turn`. With `hop = 0.6 s` and a 12 s expected turn,
`p_switch = 0.05`. The emission model is Gaussian in feature space:

    log P(x_t | S_t = s) ∝ - ||x_t - mu_s||^2 / (2 sigma^2)

Viterbi maximizes the joint log-probability by dynamic programming:

    delta_t(s) = log P(x_t|s) + max_{s'} [ delta_{t-1}(s') + log P(s|s') ]

and backtracks the optimal state path. A **scene** is a maximal run of one state.
This gives contiguous scenes whose labels alternate by construction. Scenes
shorter than `--min-scene` are absorbed into a neighbour, then same-label adjacent
scenes are merged, so the final sequence is strictly A-B-A-B...

This is a **turn-length prior plus smoothing**, not a pretrained speaker
recognizer. It will not separate overlapping speech, and it cannot fix a front end
whose two clusters are not voice-like.

## 10. Comparing transcripts

An SRT is a sequence of cues `(start, end, text)`. `srt_similarity.py` strips
timestamps/indices/HTML, lowercases, removes punctuation, and compares the word
sequences.

For two texts with word multisets/sets `A, B`:

- **word Jaccard** `|A ∩ B| / |A ∪ B|` — topical overlap.
- **cosine** of word-frequency vectors — length-insensitive overlap.
- **n-gram shingles**: form the set of consecutive 3- or 5-word phrases; Jaccard
  of those sets is order-sensitive.
- **containment5** `|S_A ∩ S_B| / min(|S_A|, |S_B|)`: near 1 means one script is
  largely inside the other.

Near 1 on 5-gram Jaccard/containment means repeated ordered phrases — templating
or duplication, not merely the same topic.

## 11. Worked example (ORbjnwP3tBc)

Time ranges: prayer 0–54.4 s, host preamble 56.6–94.2 s, guest introduction
94.2–375.6 s, guest after 375.6 s.

| segment | F0 median | F0 p10–p90 | centroid | rate | speech density |
|---|---|---|---|---|---|
| host preamble | 207.8 Hz | 166.7–313.7 | 1478 Hz | 170 wpm | 71% |
| host introduction | 200.0 Hz | 163.3–326.5 | 1311 Hz | 208 wpm | 71% |
| opening prayer | 219.2 Hz | 173.9–320.0 | 1454 Hz | 268 wpm | 68% |
| guest | 207.8 Hz | 170.2–347.8 | 1453 Hz | 232 wpm | 64% |

`t/50-voice-range.t` defines the host core as **200 ± 10 Hz** and
**1311 ± 300 Hz** centroid. The preamble passes; the prayer is **outside** the F0
core (219.2), so the test calls it a candidate different register/speaker. The
guest is **not** separated by these features.

The alternating scene splitter on the 10-minute opening produces three scenes
(0–63.9, 63.9–373.5, 373.5–600 s), labels A-B-A, contiguous and non-overlapping.
On the 600–1200 s body it produces five scenes. The structural contract passes
even though the identity claim does not.

## 12. What the machine can and cannot claim

**Can:** measure short-time spectra, F0, energy, speech density, rate and
turn structure; cluster feature vectors; enforce contiguous alternating scenes;
show how much of one transcript is inside another.

**Cannot:** name or identify a person; decide “same human” from F0 alone; separate
overlapping talk; ignore music, compression, microphone and room effects; treat a
single boundary or a 0.1 silhouette as proof. A range probe is not a biometric.

## 13. Reproduce

    cd /home/perl/repos/mimesis
    prove -l t/50-voice-range.t t/55-interview-scenes.t   # 10/10 PASS

    bin/voice_range.py --audio <video> \
      --range host_intro=94.2:375.6 --range host_preamble=56.6:94.2 \
      --range prayer=0:54.4 --range guest=375.6:600

    bin/interview_scene_split.py <audio-or-video> --srt <file> \
      --out <dir> --mean-turn 12 --min-scene 2 [--cut-dir <clips>]

    bin/srt_similarity.py a.srt b.srt c.srt --out <dir>

## 14. Glossary

- **sample**: one scalar amplitude at `t = n/f_s`.
- **frame**: a short vector (25 ms) cut from the signal.
- **hop**: spacing between consecutive frames (10 ms).
- **DFT/FFT**: frequency decomposition of a frame.
- **mel**: perceptual frequency warp.
- **MFCC**: DCT of log mel-band energies.
- **F0**: fundamental frequency, `f_s / period`.
- **VAD**: voice activity detection from energy/ZCR.
- **diarization**: assigning time windows to anonymous speakers A/B.
- **HMM/Viterbi**: latent-state model and its most probable path.
- **SRT**: subtitle text with start/end timestamps.
- **Jaccard / cosine / shingles**: set, vector and ordered-phrase similarity.

— Groot
