"""Camera response for raw, linear, multi-layer Cycles exposures.
Only the 3D radiance buffer and object ID pass are inputs. There is no source imagery.
"""

import math
import numpy as np
import OpenEXR
from scipy import ndimage as ndi


def read(filepath):
    f = OpenEXR.File(str(filepath))
    d = {
        name.split(".", 1)[-1]: data.pixels.astype("f")
        for p in f.parts
        for name, data in p.channels.items()
    }
    matte = next(
        (
            v
            for k, v in d.items()
            if k in ("Object Index.X", "IndexOB.X", "Object Index", "IndexOB")
        ),
        None,
    )
    if matte is None:
        raise ValueError("The EXR needs an Object Index pass. Found " + str(tuple(d)))
    return d["Combined"], matte > 0.49


def lum(x):
    return x[..., 0] * 0.233 + x[..., 1] * 0.689 + x[..., 2] * 0.078


def clamp(a):
    return np.clip(a, 0.0, 1.0)


def smooth(x, l, h):
    f = clamp((x - l) / (h - l))
    return f * f * (3 - 2 * f)


def blur(x, s):
    # Multi-resolution scattering profile
    if s <= 4:
        return ndi.gaussian_filter(x, s, axes=(0, 1))
    n = max(1, round(math.log2(s / 2.3)))
    y = x
    for i in range(n):
        a, b, c = y.shape
        h = a // 2
        w = b // 2
        y = y[: 2 * h, : 2 * w].reshape(h, 2, w, 2, c).mean(axis=(1, 3))
    y = ndi.gaussian_filter(y, s / (2**n), axes=(0, 1))
    return ndi.zoom(
        y,
        (x.shape[0] / y.shape[0], x.shape[1] / y.shape[1], 1),
        order=1,
        mode="nearest",
    )


def candidates(rad, mask, p):
    h, w = mask.shape
    l = lum(rad)
    scr = ndi.gaussian_filter(np.minimum(l, 34.0), max(0.45, w * 0.00072))
    broad = ndi.gaussian_filter(scr, max(2.0, w * 0.0039))
    # Discourage stars on luminous sky, white paint, background snow, broad reflections.
    filtered = np.where(mask, scr, 0)
    local = (filtered == ndi.maximum_filter(filtered, size=max(5, int(w * 0.017)))) & (
        filtered > 0.88
    )
    yy, xx = np.where(local)
    rank = (scr[yy, xx] - 0.73 * broad[yy, xx]) * (
        0.26 + 0.74 * clamp((scr[yy, xx] - 0.85) / 1.53)
    )
    rank *= 0.54 + 0.46 * clamp(
        (scr[yy, xx] / np.maximum(0.008, broad[yy, xx]) - 1) / 2.8
    )
    rank *= (
        smooth(yy, 0.08 * h, 0.23 * h)
        * smooth(yy, 0.955 * h, 0.775 * h)
        * smooth(xx, 0.014 * w, 0.058 * w)
        * smooth(xx, 0.987 * w, 0.949 * w)
    )
    choices = []
    for k in np.argsort(rank)[::-1][:180]:
        if rank[k] < 0.24:
            break
        y, x = yy[k], xx[k]
        if any(
            ((x - a) ** 2 + (y - b) ** 2) ** 0.5
            < w * max(0.036, 0.116 - 0.015 * len(choices))
            for a, b, d, f in choices
        ):
            continue
        choices.append((int(x), int(y), float(rank[k]), float(l[y, x])))
    return choices


def spike(layer, pos, width, power, angle, k, split_gain, ghost_gain):
    # A six-blade stop plus a dispersive streak filter aligned to the lens.
    h, w = layer.shape[:2]
    x0, y0 = pos
    r = int(width * 0.69) + 2
    x1, x2 = max(0, int(x0) - r), min(w, int(x0) + r + 1)
    y1, y2 = max(0, int(y0) - r), min(h, int(y0) + r + 1)
    y, x = np.mgrid[y1:y2, x1:x2].astype("f")
    x -= x0
    y -= y0
    d = np.hypot(x, y)
    sz = max(0.61, w / 1320.0)
    core = sz * (2.9 + 3.9 * math.sqrt(width / (0.62 * w)))
    small = np.exp(-0.5 * (d / (0.51 * core)) ** 2)
    halo = (1 + (d / (core * 1.26)) ** 2) ** (-1.25)
    area = layer[y1:y2, x1:x2]
    area += (power * (4.6 * small + 0.72 * halo))[:, :, None] * np.array(
        (0.97, 1.035, 1.26), "f"
    )
    for i, (offset, ratio, level) in enumerate(
        [(0.0, 1.0, 1.2), (55.0, 0.29, 0.71), (-57.0, 0.32, 0.61), (90.0, 0.162, 0.285)]
    ):
        th = math.radians(angle + offset)
        u = np.abs(x * math.cos(th) + y * math.sin(th))
        v = -x * math.sin(th) + y * math.cos(th)
        t = u / (width * ratio)
        along = (1 - smooth(t, 0.025, 0.61)) ** 2 / (1.0 + 23 * t)
        s = sz * (0.62 + 1.18 * np.exp(-u / (core * 2.0)))
        # Diffracted first order spreads perpendicular to the streak. The
        # colour split is subdued immediately next to the white core.
        split = (
            (1.0 - np.exp(-u / (core * 1.68)))
            * sz
            * (0.46 + 2.08 * (width / w) ** 0.62)
            * (split_gain if i == 0 else 0.47)
        )
        for ch, q in enumerate((1.0, 0.05, -1.0)):
            ray = np.exp(-0.5 * ((v - split * q) / s) ** 2)
            area[:, :, ch] += (
                power
                * level
                * along
                * (5.37 * ray + 1.24 * np.exp(-0.5 * (v / (s * 3.7)) ** 2))
            )
    if k == 0:
        # Low-energy aperture ghost opposite the glint, partially clipped.
        xoff = x0 - w * 0.5
        yoff = y0 - h * 0.5
        for j, amount in enumerate((-0.57, -0.865, -1.062)):
            xf = round(0.5 * w + xoff * amount)
            yf = round(0.5 * h + yoff * amount)
            R = w * (0.055, 0.013, 0.036)[j]
            m = math.ceil(R * 1.5)
            lx = max(0, xf - m)
            ly = max(0, yf - m)
            hx = min(w, xf + m)
            hy = min(h, yf + m)
            if hx <= lx or hy <= ly:
                continue
            yy, xx = np.mgrid[ly:hy, lx:hx].astype("f")
            d2 = np.hypot(xx - xf, yy - yf) / R
            layer[ly:hy, lx:hx] += (
                power * 0.009 * ghost_gain * (1.0 - smooth(d2, 0.6, 1.16))
            )[:, :, None] * np.array(
                [(0.56, 0.45, 0.24), (0.23, 0.87, 0.77), (0.2, 0.45, 0.57)][j], "f"
            )


def process(rad, mask, p):
    h, w = mask.shape
    rad = np.maximum(0, np.nan_to_num(rad[:, :, :3], nan=0, posinf=50))
    rad *= np.array(p["bias"], "f") * 2.0 ** p["gain"]
    # Use the same optical exposure for scenery and subject. Model blue-hour
    # film response through a mild highlight-dependent illuminant split.
    if p.get("ink"):
        shade = (1 - smooth(lum(rad), 0.015, 0.665)) * p["ink"]
        rad *= 1 + shade[:, :, None] * np.array([-0.235, -0.073, 0.119], "f")
    # A measured white point is retained beneath each optical event.
    choices = candidates(rad, mask, p) if "tracked" not in p else []
    used = []
    if "tracked" in p:
        used = p["tracked"]
    elif p.get("marks"):
        for x, y, size, power in p["marks"]:
            near = [
                (a, b, s, l)
                for a, b, s, l in choices
                if ((x * w - a) ** 2 + (y * h - b) ** 2) ** 0.5 < 0.027 * w
            ]
            if not near:
                continue
            a, b, s, l = max(
                near,
                key=lambda u: (
                    u[2]
                    / (
                        1
                        + ((x * w - u[0]) ** 2 + (y * h - u[1]) ** 2) / (0.009 * w) ** 2
                    )
                ),
            )
            used.append((a, b, size, power))
    else:
        for k, (x, y, score, peak) in enumerate(choices[: p["stars"]]):
            size = [0.67, 0.254, 0.19, 0.132, 0.14, 0.108, 0.092, 0.079, 0.071, 0.062][
                min(k, 9)
            ]
            power = [2.93, 1.75, 1.48, 1.3, 1.12, 0.96, 0.81, 0.7, 0.58, 0.5][
                min(k, 9)
            ] * min(1.0, score * 1.22)
            used.append((x, y, size, power))
    l = lum(rad)
    glare = (
        rad
        * (smooth(l, 0.82, 3.2) * np.minimum(1.0, 7.0 / np.maximum(0.001, l)))[
            :, :, None
        ]
    )
    light = np.zeros_like(rad)
    for k, (x, y, size, power) in enumerate(used):
        spike(
            light,
            (x, y),
            size * w,
            power * p["strength"],
            p["angle"],
            k,
            p.get("split", 1.62),
            p.get("ghost", 1.0),
        )
    # Multiscale diffusion is applied before the display shoulder.
    for f, amp in [(0.0025, 0.124), (0.009, 0.112), (0.028, 0.096), (0.069, 0.035)]:
        rad += amp * blur(glare + light * 0.46, max(0.625, w * f))
    rad += light
    yy, xx = np.ogrid[:h, :w]
    rad *= np.maximum(
        0.59,
        1.025
        - p.get("vignette", 0.355)
        * ((xx / w - 0.5) ** 2 + (yy / h - 0.486) ** 2 * 1.7),
    ).astype("f")[:, :, None]
    # Toe and shoulder with a neutral peak. Bias ink density in the blue channel.
    gr = lum(rad)[:, :, None]
    x = np.maximum(0, rad * p["sat"] + (1 - p["sat"]) * gr)
    k = 0.38
    u = np.power(x / k, p["contrast"], dtype="f")
    y = u / (1 + u)
    y = y * (0.982 + 0.069 * smooth(y, 0.64, 1))
    out = 1.055 * np.power(clamp(y), 1 / 2.4, dtype="f") - 0.055
    out = np.where(y <= 0.0031308, y * 12.92, out)
    out += np.array((0.012, 0.019, 0.036), "f") * (1.0 - clamp(out)) ** 3
    out = clamp(out)
    # The distant viewer sees an almost continuous tone. Under a loupe,
    # a rotated screen and light random silver grain are both present.
    grain = np.random.default_rng(2701 + int(p.get("exposure_id", 0))).standard_normal(
        (h, w), dtype="f"
    )
    # Couple emulsion clumps at export size so the grain survives a phone rescale.
    broad = ndi.gaussian_filter(grain, max(0.58, w / 1610.0))
    grain = grain * 0.73 + 0.59 * broad / max(0.001, float(broad.std()))
    xg = xx.astype("f")
    yg = yy.astype("f")
    pitch = 2 * math.pi / max(3.65, w / 186.0)
    screen = np.cos((xg * 0.888 + yg * 0.46) * pitch) * np.cos(
        (yg * 0.888 - xg * 0.46) * pitch
    )
    texture = (
        p.get("grain", 1.0)
        * (grain * 0.013 + screen * p.get("screen", 0.022))
        * (0.47 + 0.53 * np.sin(np.pi * lum(out)))
    )
    unsharp = np.clip(out - blur(out, max(0.56, w * 0.00062)), -0.06, 0.06)
    return clamp(out + 0.35 * unsharp + texture[:, :, None]), choices, used
