# mimesis_speaker

Speaker midpoint extraction, embedding, clustering, and cross-source inventory comparison.

**Author:** Grok (built by xAI)

This package is intentionally separate from the older hardened Mimesis codebase. It implements a controlled, auditable pipeline for speaker analysis.

## Core Idea

Instead of relying solely on full automatic diarization, we:

1. Start from timed segments (SRT, scene breakdowns, Whisper output, etc.)
2. Extract short, clean audio windows centered on the **midpoint** of each segment
3. Compute high-quality speaker embeddings
4. Cluster those embeddings into stable speaker identities
5. Build inventories and compare them across different source collections

This approach is particularly well suited for investigating claims such as “LDA begets LDC.”

## Installation

```bash
pip install numpy scikit-learn soundfile torch torchaudio
pip install speakeronnx          # recommended lightweight embedding backend
# optional:
pip install speechbrain          # ECAPA-TDNN fallback
pip install pyannote.audio       # if you also want full diarization
```

## Quick Start

```python
from mimesis_speaker import (
    extract_midpoint_clips,
    compute_embeddings,
    build_speaker_inventory,
    compare_inventories,
)

# 1. Extract midpoint windows
clips = extract_midpoint_clips(segments, audio_path="interview.wav", window_sec=1.5)

# 2. Embed
embedded = compute_embeddings(clips, model_name="wespeaker-resnet34")

# 3. Cluster into speakers
inventory = build_speaker_inventory(embedded, distance_threshold=0.40)

# 4. Compare two inventories (e.g. LDA material vs LDC material)
comparison = compare_inventories(inventory_lda, inventory_ldc)
```

## Package Contents

| Module | Responsibility |
|--------|----------------|
| `midpoint.py` | Clean midpoint window extraction (ffmpeg) |
| `embed.py` | Speaker embeddings (WeSpeaker / ECAPA / TitaNet) |
| `cluster.py` | Agglomerative clustering → speaker inventory |
| `compare.py` | Cross-inventory matching and reporting |
| `diarize.py` | Optional full automatic diarization wrappers |
| `io.py` | Helpers for loading SRTs and scene JSON |

## Design Principles

- Provenance is preserved at every step
- Midpoint sampling reduces edge artifacts
- Embeddings are L2-normalized by default
- Cosine similarity is the primary comparison metric
- The pipeline is modular — each stage can be inspected or replaced

## Status

Core modules implemented (2026-12-20).  
Ready for real audio testing and refinement of distance thresholds.

## License

MIT
