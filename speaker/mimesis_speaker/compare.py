"""Compare speaker inventories across sources (e.g. LDA vs LDC material)."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


def compare_inventories(
    inventory_a: dict[str, Any],
    inventory_b: dict[str, Any],
    similarity_threshold: float = 0.75,
    top_k: int = 5,
) -> dict[str, Any]:
    """
    Compare two speaker inventories and report likely matches.

    Parameters
    ----------
    inventory_a, inventory_b :
        Outputs of build_speaker_inventory.
    similarity_threshold :
        Minimum cosine similarity to consider two centroids a match.
    top_k :
        Number of top candidate matches to keep per speaker.

    Returns
    -------
    dict
        {
          "matches": [
            {
              "spk_a": str,
              "spk_b": str,
              "similarity": float,
              "n_clips_a": int,
              "n_clips_b": int,
            },
            ...
          ],
          "unique_to_a": list[str],
          "unique_to_b": list[str],
          "summary": {
            "n_matches": int,
            "mean_match_similarity": float,
            ...
          }
        }
    """
    speakers_a = inventory_a.get("speakers", {})
    speakers_b = inventory_b.get("speakers", {})

    if not speakers_a or not speakers_b:
        return {
            "matches": [],
            "unique_to_a": list(speakers_a.keys()),
            "unique_to_b": list(speakers_b.keys()),
            "summary": {"n_matches": 0},
        }

    # Build centroid matrices
    ids_a = list(speakers_a.keys())
    ids_b = list(speakers_b.keys())
    cents_a = np.stack([speakers_a[s]["centroid"] for s in ids_a])
    cents_b = np.stack([speakers_b[s]["centroid"] for s in ids_b])

    # Cosine similarity matrix
    sim_matrix = cents_a @ cents_b.T

    matches = []
    matched_b = set()

    for i, spk_a in enumerate(ids_a):
        # Find best matches for this speaker in B
        sims = sim_matrix[i]
        order = np.argsort(-sims)  # descending

        for rank in order[:top_k]:
            sim = float(sims[rank])
            if sim < similarity_threshold:
                break
            spk_b = ids_b[rank]
            matches.append(
                {
                    "spk_a": spk_a,
                    "spk_b": spk_b,
                    "similarity": sim,
                    "n_clips_a": speakers_a[spk_a]["n_clips"],
                    "n_clips_b": speakers_b[spk_b]["n_clips"],
                }
            )
            matched_b.add(spk_b)

    # Sort matches by similarity
    matches.sort(key=lambda m: m["similarity"], reverse=True)

    unique_to_a = [s for s in ids_a if s not in {m["spk_a"] for m in matches}]
    unique_to_b = [s for s in ids_b if s not in matched_b]

    mean_sim = (
        float(np.mean([m["similarity"] for m in matches])) if matches else 0.0
    )

    result = {
        "matches": matches,
        "unique_to_a": unique_to_a,
        "unique_to_b": unique_to_b,
        "summary": {
            "n_matches": len(matches),
            "mean_match_similarity": mean_sim,
            "n_speakers_a": len(ids_a),
            "n_speakers_b": len(ids_b),
            "similarity_threshold": similarity_threshold,
        },
    }

    logger.info(
        "Comparison complete: %d matches (mean sim %.3f)",
        len(matches), mean_sim,
    )
    return result
