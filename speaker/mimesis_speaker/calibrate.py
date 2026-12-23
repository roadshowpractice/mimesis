"""Speaker profile enrollment and calibration for recognition.

This module turns a speaker inventory (or a set of labeled embedded clips)
into calibrated speaker profiles that can later answer:

    "How likely is this new clip to be Joe / Derek / Dan / unknown?"

It is deliberately one-way: embeddings → profiles → match scores.
No generative / voice-cloning functionality is included or implied.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class SpeakerProfile:
    """Calibrated profile for one enrolled speaker."""
    speaker_id: str
    centroid: np.ndarray
    exemplars: list[np.ndarray] = field(default_factory=list)
    n_clips: int = 0
    within_mean: float = 0.0
    within_std: float = 0.0
    # Thresholds at different operating points (cosine similarity)
    threshold_high_precision: float = 0.0   # low false accept
    threshold_balanced: float = 0.0
    threshold_high_recall: float = 0.0
    sources: set[str] = field(default_factory=set)
    notes: str = ""


@dataclass
class CalibrationResult:
    """Full calibration output for a set of speakers."""
    profiles: dict[str, SpeakerProfile]
    global_between_mean: float = 0.0
    global_between_std: float = 0.0
    params: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_speaker_profiles(
    embedded_clips: list[dict[str, Any]],
    assignments: dict[int, str] | None = None,
    min_clips_per_speaker: int = 5,
    exemplar_count: int = 8,
    fa_rates: tuple[float, float, float] = (0.01, 0.05, 0.15),
) -> CalibrationResult:
    """
    Build calibrated speaker profiles from labeled embedded clips.

    Parameters
    ----------
    embedded_clips :
        List of dicts containing at least "embedding".
        Prefer also "source" and any original metadata.
    assignments :
        Optional mapping {clip_index: speaker_id}.
        If None, looks for a "speaker" or "voice" key inside each clip.
    min_clips_per_speaker :
        Speakers with fewer clips are skipped.
    exemplar_count :
        How many high-quality exemplar embeddings to keep per profile.
    fa_rates :
        Target false-accept rates for (high-precision, balanced, high-recall)
        thresholds. These are approximate and derived from the observed
        between-speaker distribution.

    Returns
    -------
    CalibrationResult
    """
    # Resolve labels
    labels: dict[int, str] = {}
    if assignments is not None:
        labels = dict(assignments)
    else:
        for i, clip in enumerate(embedded_clips):
            spk = clip.get("speaker") or clip.get("voice") or clip.get("spk_id")
            if spk is not None:
                labels[i] = str(spk)

    if not labels:
        raise ValueError("No speaker assignments found")

    # Group embeddings by speaker
    by_speaker: dict[str, list[tuple[int, np.ndarray]]] = defaultdict(list)
    for idx, spk in labels.items():
        emb = embedded_clips[idx].get("embedding")
        if emb is None:
            continue
        vec = _l2_normalize(np.asarray(emb, dtype=np.float32))
        by_speaker[spk].append((idx, vec))

    # Compute global between-speaker statistics
    all_centroids = []
    for spk, items in by_speaker.items():
        if len(items) < min_clips_per_speaker:
            continue
        mats = np.stack([v for _, v in items])
        all_centroids.append(mats.mean(axis=0))

    between_scores = []
    for i in range(len(all_centroids)):
        for j in range(i + 1, len(all_centroids)):
            between_scores.append(float(np.dot(all_centroids[i], all_centroids[j])))

    global_between_mean = float(np.mean(between_scores)) if between_scores else 0.0
    global_between_std = float(np.std(between_scores)) if between_scores else 0.1

    profiles: dict[str, SpeakerProfile] = {}

    for spk, items in by_speaker.items():
        if len(items) < min_clips_per_speaker:
            logger.info("Skipping %s — only %d clips", spk, len(items))
            continue

        vectors = [v for _, v in items]
        mat = np.stack(vectors)
        centroid = _l2_normalize(mat.mean(axis=0))

        # Within-speaker pairwise cosines
        within = mat @ mat.T
        # Take upper triangle (exclude diagonal)
        iu = np.triu_indices(len(vectors), k=1)
        within_scores = within[iu]
        within_mean = float(np.mean(within_scores))
        within_std = float(np.std(within_scores))

        # Simple threshold derivation from observed distributions
        # High precision: closer to within distribution, far from between
        # These are pragmatic starting points; can be refined with more data
        gap = within_mean - global_between_mean
        thr_hp = within_mean - 0.5 * within_std          # strict
        thr_bal = within_mean - 1.0 * within_std
        thr_hr = max(global_between_mean + 1.5 * global_between_std,
                     within_mean - 1.8 * within_std)

        # Select exemplars: clips closest to the centroid
        sims_to_cent = mat @ centroid
        top_idx = np.argsort(-sims_to_cent)[:exemplar_count]
        exemplars = [vectors[i] for i in top_idx]

        # Collect sources
        sources = set()
        for orig_idx, _ in items:
            src = embedded_clips[orig_idx].get("source") or embedded_clips[orig_idx].get("audio_path")
            if src:
                sources.add(str(src))

        profiles[spk] = SpeakerProfile(
            speaker_id=spk,
            centroid=centroid,
            exemplars=exemplars,
            n_clips=len(items),
            within_mean=within_mean,
            within_std=within_std,
            threshold_high_precision=float(thr_hp),
            threshold_balanced=float(thr_bal),
            threshold_high_recall=float(thr_hr),
            sources=sources,
            notes=f"within_mean={within_mean:.3f}, between_global={global_between_mean:.3f}",
        )

    result = CalibrationResult(
        profiles=profiles,
        global_between_mean=global_between_mean,
        global_between_std=global_between_std,
        params={
            "min_clips_per_speaker": min_clips_per_speaker,
            "exemplar_count": exemplar_count,
            "fa_rates": fa_rates,
        },
    )

    logger.info(
        "Built %d speaker profiles (global between mean=%.3f)",
        len(profiles), global_between_mean,
    )
    return result


def score_clip_against_profiles(
    embedding: np.ndarray,
    profiles: dict[str, SpeakerProfile],
    method: str = "centroid",
) -> dict[str, float]:
    """
    Score a single embedding against all enrolled profiles.

    Returns
    -------
    dict
        {speaker_id: cosine_similarity}
    """
    emb = _l2_normalize(np.asarray(embedding, dtype=np.float32))
    scores = {}
    for spk_id, prof in profiles.items():
        if method == "centroid":
            scores[spk_id] = float(np.dot(emb, prof.centroid))
        elif method == "max_exemplar":
            sims = [float(np.dot(emb, ex)) for ex in prof.exemplars]
            scores[spk_id] = max(sims) if sims else 0.0
        else:
            raise ValueError(f"Unknown scoring method: {method}")
    return scores


def identify(
    embedding: np.ndarray,
    profiles: dict[str, SpeakerProfile],
    operating_point: str = "balanced",
    method: str = "centroid",
) -> dict[str, Any]:
    """
    Identify the most likely speaker (or reject as unknown).

    operating_point : "high_precision" | "balanced" | "high_recall"
    """
    scores = score_clip_against_profiles(embedding, profiles, method=method)
    if not scores:
        return {"speaker": None, "score": 0.0, "decision": "unknown", "all_scores": {}}

    best_spk = max(scores, key=scores.get)
    best_score = scores[best_spk]
    prof = profiles[best_spk]

    if operating_point == "high_precision":
        thr = prof.threshold_high_precision
    elif operating_point == "high_recall":
        thr = prof.threshold_high_recall
    else:
        thr = prof.threshold_balanced

    decision = "match" if best_score >= thr else "unknown"

    return {
        "speaker": best_spk if decision == "match" else None,
        "score": best_score,
        "threshold_used": thr,
        "decision": decision,
        "all_scores": scores,
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _l2_normalize(vec: np.ndarray) -> np.ndarray:
    vec = np.asarray(vec, dtype=np.float32).ravel()
    norm = np.linalg.norm(vec)
    if norm < 1e-9:
        return vec
    return vec / norm
