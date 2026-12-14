"""Check whether the Facebook AT WORK footage extends beyond the Instagram crop.

Run the synthetic controls with pytest. To include the archival check, set
MIMESIS_LDC_REEL_DIR to the directory containing the three manifest-named MP4s
and run: python -m pytest -q -rP tests/test_ldc_atwork_wider.py

The archival masks exclude the Instagram caption (upper two thirds) and the
Facebook link (lower third). A positive result requires feature agreement
inside the common picture and visible detail outside the registered crop.
"""

import hashlib
import json
import os
from pathlib import Path
import subprocess

import cv2
import numpy as np
import pytest


CASE = Path(__file__).resolve().parents[1] / "docs/cases/ldc-car-two-reels"
AT_WORK = "instagram__DeaBysIPTSx.mp4"
TREES = "instagram__Decca9IB4mM.mp4"
FACEBOOK = "facebook__1653357746398669.mp4"
MIN_INLIERS = 14
MIN_INLIER_FRACTION = 0.55
MIN_EXTENSION = 0.05


def _features(frame, y_start, y_end):
    # Keep descriptor centers clear of the overlay boundary and video edges.
    mask = np.zeros(frame.shape, np.uint8)
    height = frame.shape[0]
    mask[round(height * y_start) + 8 : round(height * y_end) - 8, 8:-8] = 255
    return cv2.SIFT_create().detectAndCompute(frame, mask)


def _compare(cropped, wider, *, crop_start=0, wide_end=1):
    crop_points, crop_desc = _features(cropped, crop_start, 1)
    wide_points, wide_desc = _features(wider, 0, wide_end)
    if crop_desc is None or wide_desc is None or len(wide_desc) < 2:
        return None

    pairs = cv2.BFMatcher().knnMatch(crop_desc, wide_desc, k=2)
    candidates = sorted(
        (pair[0] for pair in pairs if len(pair) == 2 and pair[0].distance < 0.72 * pair[1].distance),
        key=lambda match: match.distance,
    )
    # Each landmark on the wider frame contributes at most once.
    unique = {}
    for match in candidates:
        unique.setdefault(match.trainIdx, match)
    if len(unique) < MIN_INLIERS:
        return None

    a = np.float32([crop_points[match.queryIdx].pt for match in unique.values()])
    b = np.float32([wide_points[match.trainIdx].pt for match in unique.values()])
    transform, inliers = cv2.estimateAffinePartial2D(a, b, ransacReprojThreshold=3)
    if transform is None:
        return None
    accepted = inliers.ravel().astype(bool)
    if accepted.sum() < MIN_INLIERS or accepted.mean() < MIN_INLIER_FRACTION:
        return None

    height, width = cropped.shape
    span_x, span_y = np.ptp(a[accepted], axis=0) / (width, height)
    if span_x < 0.22 or span_y < 0.10:
        return None
    # These exports may be scaled and translated, but should stay upright.
    angle = np.degrees(np.arctan2(transform[1, 0], transform[0, 0]))
    if abs(angle) > 3:
        return None

    corners = np.float32([[[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]]])
    footprint = cv2.transform(corners, transform)[0]
    wide_height, wide_width = wider.shape
    # Require actual detail beyond a buffered crop boundary, not just extra
    # canvas or black bars. Count a keypoint only when its patch lies outside.
    outside = [
        point for point in wide_points
        if cv2.pointPolygonTest(footprint, point.pt, True)
        < -max(MIN_EXTENSION * min(wide_width, wide_height), point.size)
    ]
    return int(accepted.sum()), len(outside)


def _shows_wider_picture(result):
    return result is not None and result[1] >= 8


def _texture(seed):
    rng = np.random.default_rng(seed)
    coarse = rng.integers(30, 220, (160, 120), dtype=np.uint8)
    return cv2.resize(coarse, (480, 640), interpolation=cv2.INTER_CUBIC)


def test_recovers_crop_with_complementary_overlays():
    wide = _texture(27)
    crop = cv2.resize(wide[32:512, 60:420], (480, 640), interpolation=cv2.INTER_CUBIC)
    crop[:410] = 255
    wide[425:] = 0
    assert _shows_wider_picture(_compare(crop, wide, crop_start=2 / 3, wide_end=2 / 3))


def test_same_extent_registers_without_wider_picture():
    frame = _texture(27)
    result = _compare(frame, cv2.GaussianBlur(frame, (3, 3), 0.4))
    assert result is not None
    assert not _shows_wider_picture(result)


def test_unrelated_frame_does_not_register():
    assert _compare(_texture(27), _texture(93)) is None


def _verify_inputs(root):
    for line in (CASE / "INPUTS.sha256").read_text().splitlines():
        expected, filename = line.split()
        if filename in (AT_WORK, TREES, FACEBOOK):
            path = root / filename
            assert path.is_file(), f"Missing archived input: {path}"
            sha = hashlib.sha256()
            with path.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    sha.update(chunk)
            assert sha.hexdigest() == expected, f"SHA-256 mismatch: {path}"


def _frame(path, seconds):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{seconds:.3f}", "-i", str(path),
         "-frames:v", "1", "-vf", "scale=480:-1", "-c:v", "png",
         "-threads", "1", "-f", "image2pipe", "pipe:1"],
        check=True, capture_output=True,
    ).stdout
    assert raw, f"No frame in {path.name} at {seconds:.3f}s"
    frame = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    assert frame is not None, f"Could not decode {path.name} at {seconds:.3f}s"
    return frame


def test_archived_at_work_has_visible_picture_outside_instagram_crop():
    input_dir = os.environ.get("MIMESIS_LDC_REEL_DIR")
    if not input_dir:
        pytest.skip("Set MIMESIS_LDC_REEL_DIR to run the archived MP4 comparison")
    root = Path(input_dir)
    _verify_inputs(root)
    lag = json.loads((CASE / "audio_lag.json").read_text())["lag_s_A_minus_FBhalf2"]
    aligned = {}
    for offset in (2, 6, 10, 14, 18, 22, 26, 30):
        aligned[offset] = _compare(
            _frame(root / AT_WORK, offset + lag),
            _frame(root / FACEBOOK, 32.433 + offset),
            crop_start=2 / 3,
            wide_end=2 / 3,
        )

    # Same car, different shots. The scene-2 extra-footage case records these
    # four pairings by Facebook frame index. The first indexes also align
    # with the Instagram TREES reel at 30 fps.
    controls = {
        (trees, at_work): _compare(
            _frame(root / TREES, trees / 30),
            _frame(root / FACEBOOK, at_work / 30),
            wide_end=2 / 3,
        )
        for trees, at_work in ((900, 1980), (960, 1500), (660, 1380), (60, 1860))
    }
    print("Comparison results (inliers, outside features):", aligned, controls)
    assert all(result is None for result in controls.values()), controls
    assert sum(map(_shows_wider_picture, aligned.values())) >= 3, aligned
