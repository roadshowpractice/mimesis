"""Clustering of speaker embeddings into stable identities.

Builds a speaker inventory from a collection of embedded midpoint clips.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any

import numpy as np
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics import pairwise_distances

logger = logging.getLogger(__name__)


def build_speaker_inventory(
    embedded_clips: list[dict[str, Any]],
    method: str = "agglomerative",
    distance_threshold: float | None = 0.4,
    min_cluster_size: int = 1,
    metric: str = "cosine",
) -> dict[str, Any]:
    """
    Cluster embeddings and build a speaker inventory.

    Parameters
    ----------
    embedded_clips :
        List of dicts that already contain an "embedding" key
        (output of compute_embeddings).
    method :
        Currently only "agglomerative" is implemented.
    distance_threshold :
        Cosine distance threshold for merging clusters.
        Lower → more speakers. Typical range 0.25–0.55.
    min_cluster_size :
        Discard clusters smaller than this.
    metric :
        Distance metric passed to sklearn ("cosine" recommended).

    Returns
    -------
    dict
        {
          "speakers": {
            "spk_00": {
              "clip_ids": list[int],
              "centroid": np.ndarray,
              "sources": set[str],
              "n_clips": int,
              "example_clips": list[dict],
            },
            ...
          },
          "assignments": {clip_index: speaker_id, ...},
          "n_speakers": int,
          "params": {...},
        }
    """
    if not embedded_clips:
        return {
            "speakers": {},
            "assignments": {},
            "n_speakers": 0,
            "params": {},
        }

    # Collect valid embeddings
    valid_indices = []
    embeddings = []
    for i, clip in enumerate(embedded_clips):
        emb = clip.get("embedding")
        if emb is not None:
            valid_indices.append(i)
            embeddings.append(np.asarray(emb, dtype=np.float32).ravel())

    if not embeddings:
        logger.warning("No valid embeddings found")
        return {
            "speakers": {},
            "assignments": {},
            "n_speakers": 0,
            "params": {},
        }

    X = np.stack(embeddings)
    # Ensure L2-normalized for cosine
    norms = np.linalg.norm(X, axis=1, keepdims=True)
    X = X / np.clip(norms, 1e-9, None)

    if method != "agglomerative":
        raise ValueError(f"Unsupported clustering method: {method}")

    clustering = AgglomerativeClustering(
        n_clusters=None,
        distance_threshold=distance_threshold,
        metric=metric,
        linkage="average",
    )
    labels = clustering.fit_predict(X)

    # Build inventory
    speakers: dict[str, Any] = {}
    assignments: dict[int, str] = {}
    label_to_clips: dict[int, list[int]] = defaultdict(list)

    for local_idx, label in enumerate(labels):
        original_idx = valid_indices[local_idx]
        label_to_clips[int(label)].append(original_idx)

    # Sort labels by size (largest first) and assign stable spk_XX ids
    sorted_labels = sorted(
        label_to_clips.keys(),
        key=lambda l: len(label_to_clips[l]),
        reverse=True,
    )

    for spk_num, label in enumerate(sorted_labels):
        clip_indices = label_to_clips[label]
        if len(clip_indices) < min_cluster_size:
            continue

        spk_id = f"spk_{spk_num:02d}"
        emb_stack = np.stack([embeddings[valid_indices.index(i)] for i in clip_indices])
        centroid = emb_stack.mean(axis=0)
        centroid = centroid / (np.linalg.norm(centroid) + 1e-9)

        sources = set()
        example_clips = []
        for idx in clip_indices:
            clip = embedded_clips[idx]
            src = clip.get("source") or clip.get("audio_path") or "unknown"
            sources.add(str(src))
            if len(example_clips) < 3:
                example_clips.append(clip)

        speakers[spk_id] = {
            "clip_ids": clip_indices,
            "centroid": centroid,
            "sources": sources,
            "n_clips": len(clip_indices),
            "example_clips": example_clips,
        }

        for idx in clip_indices:
            assignments[idx] = spk_id

    inventory = {
        "speakers": speakers,
        "assignments": assignments,
        "n_speakers": len(speakers),
        "params": {
            "method": method,
            "distance_threshold": distance_threshold,
            "min_cluster_size": min_cluster_size,
            "metric": metric,
        },
    }

    logger.info(
        "Built inventory with %d speakers from %d embeddings",
        len(speakers), len(embeddings),
    )
    return inventory
