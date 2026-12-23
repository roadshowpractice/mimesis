"""Speaker embedding extraction.

Primary path uses WeSpeaker ResNet34 (via ONNX when possible) or falls back
to SpeechBrain ECAPA-TDNN. Embeddings are L2-normalized by default.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence
import logging

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def compute_embeddings(
    clips: list[dict[str, Any]],
    model_name: str = "wespeaker-resnet34",
    device: str = "cpu",
    normalize: bool = True,
) -> list[dict[str, Any]]:
    """
    Compute a speaker embedding for each midpoint clip.

    Parameters
    ----------
    clips :
        Output of extract_midpoint_clips (must contain "clip_path").
    model_name :
        One of:
          - "wespeaker-resnet34"  (recommended default, 256-dim)
          - "wespeaker-ecapa512"  (192-dim)
          - "ecapa"              (SpeechBrain ECAPA-TDNN, 192-dim)
          - "titanet-small"
    device :
        "cpu" or "cuda".
    normalize :
        If True, L2-normalize the embeddings (recommended for cosine similarity).

    Returns
    -------
    list[dict]
        Same list with added keys:
        - embedding          : np.ndarray (normalized if requested)
        - embedding_raw      : np.ndarray (before normalization)
        - embedding_model    : str
        - embedding_dim      : int
    """
    if not clips:
        return []

    embedder = _get_embedder(model_name, device=device)

    results = []
    for clip in clips:
        clip_path = clip.get("clip_path")
        if clip_path is None:
            logger.warning("Clip missing 'clip_path', skipping: %s", clip)
            results.append(clip)
            continue

        try:
            emb_raw = embedder.embed(str(clip_path))
            emb = _l2_normalize(emb_raw) if normalize else emb_raw

            new_clip = dict(clip)
            new_clip["embedding"] = emb
            new_clip["embedding_raw"] = emb_raw
            new_clip["embedding_model"] = model_name
            new_clip["embedding_dim"] = int(emb.shape[0])
            results.append(new_clip)
        except Exception as e:
            logger.error("Failed to embed %s: %s", clip_path, e)
            results.append(clip)

    return results


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity between two (preferably L2-normalized) embeddings."""
    a = np.asarray(a, dtype=np.float32).ravel()
    b = np.asarray(b, dtype=np.float32).ravel()
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def pairwise_cosine(embeddings: Sequence[np.ndarray]) -> np.ndarray:
    """Return an NxN cosine similarity matrix."""
    mats = np.stack([_l2_normalize(e) for e in embeddings])
    return mats @ mats.T


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _l2_normalize(vec: np.ndarray) -> np.ndarray:
    vec = np.asarray(vec, dtype=np.float32).ravel()
    norm = np.linalg.norm(vec)
    if norm < 1e-9:
        return vec
    return vec / norm


def _get_embedder(model_name: str, device: str = "cpu"):
    """Factory that returns an object with an .embed(path) -> np.ndarray method."""
    model_name = model_name.lower().strip()

    # Preferred lightweight path
    if model_name.startswith("wespeaker") or model_name in {
        "titanet-small", "titanet-large", "campplus", "eres2net"
    }:
        try:
            return _ONNXEmbedder(model_name, device=device)
        except Exception as e:
            logger.warning("ONNX path failed for %s (%s). Falling back.", model_name, e)

    # Fallback to SpeechBrain ECAPA
    if model_name in {"ecapa", "speechbrain-ecapa", "ecapa-tdnn"}:
        return _SpeechBrainECAPA(device=device)

    # Last resort: try ONNX again with the recommended default
    logger.warning("Unknown model '%s', trying wespeaker-resnet34 via ONNX", model_name)
    return _ONNXEmbedder("wespeaker-resnet34", device=device)


class _ONNXEmbedder:
    """Thin wrapper around the speakeronnx package (or equivalent ONNX models)."""

    def __init__(self, model_alias: str, device: str = "cpu"):
        try:
            from speakeronnx import SpeakerEmbedder
        except ImportError as e:
            raise ImportError(
                "speakeronnx is not installed. "
                "Install with: pip install speakeronnx"
            ) from e

        self.model = SpeakerEmbedder(model=model_alias)
        self.model_alias = model_alias

    def embed(self, audio_path: str) -> np.ndarray:
        emb = self.model.embed(audio_path)
        return np.asarray(emb, dtype=np.float32).ravel()


class _SpeechBrainECAPA:
    """Fallback using SpeechBrain's pretrained ECAPA-TDNN."""

    def __init__(self, device: str = "cpu"):
        try:
            from speechbrain.inference.speaker import EncoderClassifier
        except ImportError as e:
            raise ImportError(
                "speechbrain is not installed. "
                "Install with: pip install speechbrain"
            ) from e

        self.classifier = EncoderClassifier.from_hparams(
            source="speechbrain/spkrec-ecapa-voxceleb",
            run_opts={"device": device},
        )
        self.device = device

    def embed(self, audio_path: str) -> np.ndarray:
        emb = self.classifier.encode_batch(
            self.classifier.load_audio(audio_path)
        )
        return emb.squeeze().cpu().numpy().astype(np.float32)
