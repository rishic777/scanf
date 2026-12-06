"""
MODULE 3: DOCUMENT DETECTION

Finds the document boundary using contours:
    cv2.findContours  -> candidate shapes
    cv2.contourArea   -> size of each shape
    cv2.arcLength     -> perimeter (used for approximation tolerance)
    cv2.approxPolyDP  -> simplify each contour to a polygon

Instead of blindly taking the largest contour, every four-sided candidate is
scored on (a) how much of the photo it covers, (b) how close its corners are
to 90 degrees, (c) whether it is convex, and (d) whether it is just the photo
frame itself. The best-scoring quadrilateral wins.
"""
import cv2
import numpy as np

from .edge_detection import close_edges, auto_canny

MIN_AREA_RATIO = 0.10     # document must cover at least 10% of the image
MAX_AREA_RATIO = 0.985    # anything bigger is basically the image border
APPROX_EPSILONS = (0.015, 0.02, 0.03, 0.04, 0.05)
TOP_CONTOURS = 15


def find_contours(binary: np.ndarray):
    """Return contours sorted by area (largest first)."""
    contours, _ = cv2.findContours(binary.copy(), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    return sorted(contours, key=cv2.contourArea, reverse=True)[:TOP_CONTOURS]


def approximate_quadrilateral(contour):
    """Try increasing tolerances until the contour simplifies to 4 points."""
    perimeter = cv2.arcLength(contour, True)
    for eps in APPROX_EPSILONS:
        approx = cv2.approxPolyDP(contour, eps * perimeter, True)
        if len(approx) == 4:
            return approx.reshape(4, 2)
    # Fallback: simplify the convex hull (handles slightly curled corners)
    hull = cv2.convexHull(contour)
    hull_perimeter = cv2.arcLength(hull, True)
    for eps in APPROX_EPSILONS:
        approx = cv2.approxPolyDP(hull, eps * hull_perimeter, True)
        if len(approx) == 4:
            return approx.reshape(4, 2)
    return None


def _angle_score(quad: np.ndarray) -> float:
    """1.0 for perfect right angles, lower as corners become skewed."""
    pts = quad.astype("float32")
    cosines = []
    for i in range(4):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % 4]
        v1, v2 = p0 - p1, p2 - p1
        denom = np.linalg.norm(v1) * np.linalg.norm(v2)
        if denom == 0:
            return 0.0
        cosines.append(abs(float(np.dot(v1, v2) / denom)))
    return 1.0 - max(cosines)


def _border_hugging(quad: np.ndarray, shape, margin: int = 3) -> bool:
    """True if 3+ corners sit on the image border (i.e. the photo frame)."""
    h, w = shape[:2]
    count = 0
    for x, y in quad:
        if x <= margin or y <= margin or x >= w - 1 - margin or y >= h - 1 - margin:
            count += 1
    return count >= 3


def score_quadrilateral(quad: np.ndarray, image_shape) -> float:
    h, w = image_shape[:2]
    image_area = float(h * w)
    area = cv2.contourArea(quad.astype("float32"))
    ratio = area / image_area
    if ratio < MIN_AREA_RATIO or ratio > MAX_AREA_RATIO:
        return 0.0
    if not cv2.isContourConvex(quad.astype("int32").reshape(-1, 1, 2)):
        return 0.0
    angle = _angle_score(quad)
    if angle < 0.35:            # corners worse than ~70/110 degrees
        return 0.0
    score = ratio * (0.4 + 0.6 * angle)
    if _border_hugging(quad, image_shape):
        score *= 0.35
    return score


def _candidate_maps(blurred_gray: np.ndarray, edges: np.ndarray):
    """Several binary maps to search: user Canny, auto Canny, and Otsu threshold."""
    yield "canny", close_edges(edges, 5, 2)
    yield "auto-canny", close_edges(auto_canny(blurred_gray), 5, 2)
    _, otsu = cv2.threshold(blurred_gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    otsu = cv2.morphologyEx(otsu, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    yield "otsu", otsu


def detect_document(blurred_gray: np.ndarray, edges: np.ndarray, use_edges: bool = True):
    """
    Search for the best document quadrilateral.
    Returns dict {corners (4x2 float array), score, method} or None.
    """
    best = None
    for method, binary in _candidate_maps(blurred_gray, edges):
        if not use_edges and method != "otsu":
            continue
        for contour in find_contours(binary):
            if cv2.contourArea(contour) < MIN_AREA_RATIO * binary.size:
                break   # sorted by area, so the rest are smaller
            quad = approximate_quadrilateral(contour)
            if quad is None:
                continue
            score = score_quadrilateral(quad, blurred_gray.shape)
            if score > 0 and (best is None or score > best["score"]):
                best = {"corners": quad.astype("float32"), "score": score, "method": method}
    return best


def draw_boundary(image: np.ndarray, corners, color=(255, 120, 30)) -> np.ndarray:
    """Draw the detected boundary and corner markers on a copy of the image."""
    out = image.copy()
    if out.ndim == 2:
        out = cv2.cvtColor(out, cv2.COLOR_GRAY2BGR)
    if corners is None:
        return out
    pts = np.asarray(corners, dtype="int32").reshape(-1, 1, 2)
    thickness = max(2, int(round(max(out.shape[:2]) / 300)))
    overlay = out.copy()
    cv2.fillPoly(overlay, [pts], color)
    out = cv2.addWeighted(overlay, 0.18, out, 0.82, 0)
    cv2.polylines(out, [pts], True, color, thickness, cv2.LINE_AA)
    radius = thickness * 4
    for (x, y) in pts.reshape(-1, 2):
        cv2.circle(out, (int(x), int(y)), radius, (255, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(out, (int(x), int(y)), radius, color, thickness, cv2.LINE_AA)
    return out
