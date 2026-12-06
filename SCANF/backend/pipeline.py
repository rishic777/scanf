from __future__ import annotations
"""
Processing pipeline: runs every module in the order required by the project.

INPUT -> VALIDATION -> RESIZING -> GRAYSCALE -> GAUSSIAN BLUR -> CANNY
      -> CONTOURS -> FOUR CORNERS -> PERSPECTIVE -> ENHANCEMENT
      -> ADAPTIVE THRESHOLD -> FINAL SCAN
"""
import numpy as np

from . import preprocessing as pre
from . import edge_detection as ed
from . import document_detection as dd
from . import perspective as persp
from . import enhancement as enh

DETECTION_MAX_DIM = 800   # detection runs on a smaller copy for speed & stability


def default_settings():
    return {
        "grayscale": True,
        "edge_detection": True,
        "noise_reduction": True,
        "perspective": True,
        "bw": True,
        "brightness": 0,
        "contrast": 0,
        "threshold_block": 21,
        "threshold_c": 10,
        "canny_low": 75,
        "canny_high": 200,
        "blur_kernel": 5,
    }


def merge_settings(user: dict | None) -> dict:
    s = default_settings()
    if not user:
        return s
    for key, default in s.items():
        if key not in user or user[key] is None:
            continue
        val = user[key]
        try:
            if isinstance(default, bool):
                s[key] = val if isinstance(val, bool) else str(val).lower() in ("1", "true", "on", "yes")
            else:
                s[key] = int(float(val))
        except (TypeError, ValueError):
            pass
    return s


def output_mode(settings: dict) -> str:
    if settings["bw"]:
        return "bw"
    if settings["grayscale"]:
        return "gray"
    return "color"


def enhance_only(warped: np.ndarray, settings: dict) -> np.ndarray:
    return enh.enhance_document(
        warped,
        mode=output_mode(settings),
        brightness=settings["brightness"],
        contrast=settings["contrast"],
        block_size=settings["threshold_block"],
        threshold_c=settings["threshold_c"],
        denoise=settings["noise_reduction"],
    )


def run_pipeline(image: np.ndarray, settings: dict, manual_corners=None) -> dict:
    """
    `image` is the (already validated & resized) BGR original.
    `manual_corners` (optional) are 4 [x, y] points in original-image pixels.
    Returns a dict of stage images plus detection info and warnings.
    """
    warnings = []
    stages = {"original": image}

    # Smaller working copy for detection
    small, scale = pre.resize_image(image, DETECTION_MAX_DIM)

    # Grayscale + blur (+ noise reduction)
    gray_full = pre.to_grayscale(image)
    stages["grayscale"] = gray_full
    _, blurred = pre.preprocess(small, settings["blur_kernel"], settings["noise_reduction"])

    # Canny edges
    edges = ed.detect_edges(blurred, settings["canny_low"], settings["canny_high"])
    stages["edges"] = edges

    corners = None
    detection_method = None
    if manual_corners is not None:
        corners = np.asarray(manual_corners, dtype="float32").reshape(4, 2)
        h, w = image.shape[:2]
        corners[:, 0] = np.clip(corners[:, 0], 0, w - 1)
        corners[:, 1] = np.clip(corners[:, 1], 0, h - 1)
        detection_method = "manual"
    elif settings["perspective"]:
        if not settings["edge_detection"]:
            warnings.append(
                "Edge detection is turned off, so the boundary was searched using "
                "brightness segmentation only."
            )
        found = dd.detect_document(blurred, edges, use_edges=settings["edge_detection"])
        if found is not None:
            corners = found["corners"] / scale      # back to original resolution
            detection_method = found["method"]
        else:
            warnings.append(
                "We couldn't find the document's four corners automatically. "
                "The full image was used without perspective correction. "
                "Use 'Adjust corners' to select the corners manually."
            )

    if corners is not None:
        corners = persp.order_points(corners)
    stages["boundary"] = dd.draw_boundary(image, corners)

    # Perspective transformation
    if corners is not None and (settings["perspective"] or manual_corners is not None):
        try:
            warped = persp.four_point_transform(image, corners)
        except persp.PerspectiveError as exc:
            warnings.append(f"Perspective correction skipped: {exc}")
            warped = image.copy()
    else:
        warped = image.copy()
    stages["warped"] = warped

    # Enhancement + adaptive threshold
    stages["final"] = enhance_only(warped, settings)

    return {
        "stages": stages,
        "corners": corners.tolist() if corners is not None else None,
        "detection_method": detection_method,
        "warnings": warnings,
    }
