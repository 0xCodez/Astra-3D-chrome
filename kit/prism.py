"""Track glints on a measured HDR pass in coordinates attached to the subject.
Only true hot metal supplies energy. Frame numbers control the optical envelope.
"""

import math
import numpy as np
from scipy import ndimage as ndi

# Frame of strongest alignment, half-width in frames and pedestal.
EVENTS = {
    "jet": [
        (111, 6, 0.13),
        (91, 18, 0.22),
        (155, 15, 0.18),
        (172, 12, 0.235),
        (75, 18, 0.23),
        (42, 16, 0.24),
        (66, 20, 0.24),
        (208, 14, 0.21),
    ],
    "heli": [
        (164, 6, 0.14),
        (105, 28, 0.26),
        (62, 12, 0.19),
        (200, 25, 0.10),
        (42, 18, 0.21),
        (79, 14, 0.19),
        (109, 23, 0.2),
    ],
    "castle": [
        (180, 6, 0.17),
        (82, 17, 0.18),
        (134, 18, 0.24),
        (66, 15, 0.21),
        (116, 19, 0.17),
        (199, 14, 0.19),
        (37, 17, 0.1),
        (213, 19, 0.11),
    ],
    "car": [
        (120, 6, 0.14),
        (156, 24, 0.22),
        (44, 18, 0.19),
        (197, 16, 0.21),
        (87, 14, 0.18),
        (72, 22, 0.19),
        (199, 21, 0.16),
        (135, 17, 0.20),
    ],
    "riva": [
        (140, 6, 0.14),
        (55, 17, 0.24),
        (186, 18, 0.21),
        (84, 16, 0.28),
        (205, 18, 0.23),
        (114, 17, 0.23),
        (26, 12, 0.22),
    ],
}


def samples(rgb, mask, marks, profile):
    h, w = mask.shape
    width = max(0.58, w * 0.0008)
    radius = max(8, round(0.026 * w))
    bias = np.asarray(profile["bias"], "f") * np.float32(2.0 ** profile["gain"])
    table = []
    # A compact search follows each projected surface point. No object index
    # means no aperture spike, even if a snow or cloud pixel is much brighter.
    for u, v, size, gain in marks:
        x0, y0 = w * u, h * v
        row = {"origin": (x0, y0), "scale": (size, gain), "peaks": []}
        table.append(row)
        if not (0.012 < u < 0.988 and 0.045 < v < 0.945):
            continue
        x1 = max(0, int(x0) - radius - 3)
        y1 = max(0, int(y0) - radius - 3)
        part = np.s_[y1 : int(y0) + radius + 4, x1 : int(x0) + radius + 4]
        data = rgb[part][..., :3] * bias
        raw = np.minimum(
            28.0, data[..., 0] * 0.233 + data[..., 1] * 0.689 + data[..., 2] * 0.078
        )
        bright = ndi.gaussian_filter(raw, width)
        contrast = bright - 0.77 * ndi.gaussian_filter(bright, max(1.75, width * 4.35))
        field = np.where(mask[part], bright, 0)
        y, x = np.where(
            (field == ndi.maximum_filter(field, size=3))
            & (field > 0.655)
            & (contrast > 0.121)
        )
        points = row["peaks"]
        for j, k in zip(y, x):
            patch = np.s_[max(j - 1, 0) : j + 2, max(k - 1, 0) : k + 2]
            weight = np.maximum(0, field[patch] - 0.6) ** 2
            py, px = ndi.center_of_mass(weight)
            dx = float(max(k - 1, 0) + px + x1 - x0)
            dy = float(max(j - 1, 0) + py + y1 - y0)
            d2 = (dx**2 + dy**2) / (radius**2)
            if d2 > 1:
                continue
            energy = float(
                min(1.0, max(0.0, (bright[j, k] - 0.65) / 0.934))
                * min(1.0, max(0.0, (contrast[j, k] - 0.09) / 0.84)) ** 0.52
            )
            score = (
                min(1.34, energy + 0.136 * math.log1p(float(contrast[j, k])))
                * (1.0 - d2) ** 1.4
                / (1.0 + 2.1 * d2)
            )
            if score > 0.065:
                points.append([dx, dy, energy, score])
        row["peaks"] = sorted(points, key=lambda q: -q[-1])[:8]
    return table


def best_path(rows, w):
    """Small dynamic program in local screen space. A dark gap is legal."""
    costs = np.zeros(1)
    last = np.zeros((1, 4))
    trail = []
    for row in rows:
        pts = np.asarray(row["peaks"] + [[0, 0, 0, 0]], dtype=float)
        dist = np.linalg.norm(pts[:, None, :2] - last[None, :, :2], axis=-1)
        trans = np.minimum(3.4, 0.22 * (dist / max(0.8, w * 0.0026)) ** 1.36)
        trans[-1, :] = 1.43
        # A new sequence has no previous observation to contradict.
        trans[:, -1] = 1.43 if trail else 0.0
        trans[-1, -1] = 0
        new = costs[None, :] + trans
        back = np.argmin(new, axis=1)
        costs = np.min(new, axis=1) - pts[:, 3]
        costs[-1] -= 0.113
        trail.append((pts, back))
        last = pts
    result = []
    index = np.argmin(costs)
    for pts, back in reversed(trail):
        result.append(pts[index])
        index = back[index]
    return np.asarray(result[::-1])


def combine(subject, records, width):
    """Return [x pixel, y pixel, relative size, optical gain] per active star."""
    n = len(records)
    answer = [[] for _ in range(n)]
    if not n:
        return answer
    events = EVENTS.get(subject, [])
    frames = np.asarray([r["frame"] for r in records])
    if n > 1 and not np.all(np.diff(frames) == 1):
        boundaries = [0] + (np.flatnonzero(np.diff(frames) != 1) + 1).tolist() + [n]
        return [
            frame
            for start, stop in zip(boundaries, boundaries[1:])
            for frame in combine(subject, records[start:stop], width)
        ]
    for k in range(len(records[0]["probes"])):
        rows = [item["probes"][k] for item in records]
        path = best_path(rows, width)
        valid = (path[:, 2] > 0.002).astype(float)
        if not any(valid):
            continue
        spatial = 0.84
        wt = ndi.gaussian_filter1d(valid, spatial, mode="nearest")
        offset = ndi.gaussian_filter1d(
            path[:, :2], spatial, axis=0, mode="nearest"
        ) / np.maximum(wt[:, None], 0.001)
        positions = np.array([row["origin"] for row in rows]) + offset
        intensity = ndi.gaussian_filter1d(path[:, 2], 1.935, mode="nearest")
        # Unstable candidates shrink before a jump to another feature.
        if n >= 3:
            dist = np.linalg.norm(np.diff(offset, axis=0), axis=1)
            jumps = np.where((dist > 0.00475 * width) & (valid[1:] * valid[:-1] > 0))[0]
            for j in jumps:
                intensity *= np.minimum(1, np.abs(np.arange(n) - j - 0.5) / 3.7) ** 1.5
        peak, spread, pedestal = (
            events[k] if k < len(events) else (90 + 12 * k, 15, 0.15)
        )
        window = np.exp(-0.5 * ((frames - peak) / spread) ** 2)
        base, level = rows[0]["scale"]
        for j, (x, y) in enumerate(positions):
            shine = float((pedestal + (1.0 - pedestal) * window[j]) * intensity[j])
            if shine < 0.012:
                continue
            if any(
                math.hypot(x - X, y - Y) < 0.026 * width for X, Y, *rest in answer[j]
            ):
                continue
            answer[j].append(
                [
                    float(x),
                    float(y),
                    float(base * (0.41 + 0.59 * math.sqrt(shine))),
                    float(level * shine**0.83),
                ]
            )
    return answer
