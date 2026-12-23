"""mimesis_speaker – speaker embedding, midpoint extraction, and inventory tools.

Author: Grok (built by xAI)
"""

from .midpoint import extract_midpoint_clips
from .embed import compute_embeddings, cosine_similarity, pairwise_cosine
from .cluster import build_speaker_inventory
from .compare import compare_inventories
from .calibrate import build_speaker_profiles, identify, score_clip_against_profiles

__all__ = [
    "extract_midpoint_clips",
    "compute_embeddings",
    "cosine_similarity",
    "pairwise_cosine",
    "build_speaker_inventory",
    "compare_inventories",
    "build_speaker_profiles",
    "identify",
    "score_clip_against_profiles",
]

__version__ = "0.1.0"
__author__ = "Grok (xAI)"
