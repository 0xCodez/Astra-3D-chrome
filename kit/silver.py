"""Reusable geometry and closure tools for parametric metalwork and surface finishes."""

import bpy
from math import sin, cos, pi, radians, tau, sqrt, atan2, exp
import math
from mathutils import Vector as V, Matrix, Quaternion
import numpy as np

S = bpy.context.scene
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def unit(x, a=0.0, b=1.0):
    return min(1.0, max(0.0, (x - a) / (b - a)))


def sat(x, a=0.0, b=1.0):
    return np.clip((x - a) / (b - a), 0.0, 1.0)


def fade(x, a=0.0, b=1.0):
    t = sat(x, a, b)
    return t * t * (3 - 2 * t)


def ease(x, a=0.0, b=1.0):
    u = unit(x, a, b)
    return u * u * (3 - 2 * u)


def rgb(h):
    if isinstance(h, str):
        srgb = (int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))
        return tuple(
            t / 12.92 if t < 0.04045 else ((t + 0.055) / 1.055) ** 2.4 for t in srgb
        )
    if isinstance(h, (float, int)):
        return (h, h, h)
    return tuple(h[:3])


def rgba(h):
    return (*rgb(h), 1.0)


def node(m, nt, params=None, **attrs):
    q = m.node_tree.nodes.new("ShaderNode" + nt)
    for a, v in attrs.items():
        setattr(q, a, v)
    for a, v in (params or {}).items():
        plug(m, v, q.inputs[a])
    return q


def plug(m, v, inp):
    if hasattr(v, "is_output"):
        m.node_tree.links.new(v, inp)
    elif inp.type == "RGBA":
        inp.default_value = rgba(v)
    elif inp.type == "VECTOR" and isinstance(v, (int, float)):
        inp.default_value = (v, v, v)
    else:
        inp.default_value = v


def mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    return m


def out(m, bs):
    node(m, "OutputMaterial", {"Surface": bs})
    return m


def op(m, operand, a, b=0.0, c=0.0, clamp=False):
    return node(
        m, "Math", {0: a, 1: b, 2: c}, operation=operand, use_clamp=clamp
    ).outputs[0]


def mul(m, a, b):
    return op(m, "MULTIPLY", a, b)


def add(m, a, b):
    return op(m, "ADD", a, b)


def atob(m, u, a, b, c=0.0, d=1.0, smooth=True):
    return node(
        m,
        "MapRange",
        {0: u, 1: a, 2: b, 3: c, 4: d},
        interpolation_type=("SMOOTHSTEP" if smooth else "LINEAR"),
        clamp=True,
    ).outputs[0]


def vector(m, opx, a, b=0.0, c=0.0):
    n = node(m, "VectorMath", {0: a, 1: b, 2: c}, operation=opx)
    return n.outputs[1 if opx in ("DOT_PRODUCT", "DISTANCE", "LENGTH") else 0]


def axis(m, v, d):
    return node(m, "SeparateXYZ", {0: v}).outputs[d]


def mix(m, f, a, b, how="MIX"):
    return node(m, "MixRGB", {0: f, 1: a, 2: b}, blend_type=how).outputs[0]


def ramp(m, f, values):
    q = node(m, "ValToRGB", {0: f})
    r = q.color_ramp
    r.interpolation = "LINEAR"
    r.elements.remove(r.elements[1])
    for i, (position, v) in enumerate(values):
        e = r.elements[0] if i == 0 else r.elements.new(float(position))
        e.position = position
        e.color = rgba(v)
    return q.outputs[0]


def noise(m, p, k, detail=4.0, rough=0.55, distort=0.0, lac=2.0):
    return node(
        m,
        "TexNoise",
        {
            "Vector": p,
            "Scale": k,
            "Detail": detail,
            "Roughness": rough,
            "Distortion": distort,
            "Lacunarity": lac,
        },
    ).outputs[0]


def bump(m, value, strength=0.25, distance=0.005, normal=None):
    args = {"Strength": strength, "Distance": distance, "Height": value}
    if normal is not None:
        args["Normal"] = normal
    return node(m, "Bump", args).outputs[0]


def paint(m, col, metal=0.0, rough=0.5, normal=None, coat=None, extra=None):
    d = {"Base Color": col, "Metallic": metal, "Roughness": rough}
    if normal is not None:
        d["Normal"] = normal
    if coat is not None:
        d.update({"Coat Weight": coat, "Coat Roughness": 0.08})
    if extra:
        d.update(extra)
    return node(m, "BsdfPrincipled", d).outputs[0]


def surf(name, col, metal=0.0, rough=0.54, coat=None, extra=None):
    m = mat(name)
    m.diffuse_color = rgba(col)
    return out(m, paint(m, col, metal, rough, coat=coat, extra=extra))


def lamp(name, color, gain):
    m = mat(name)
    return out(m, node(m, "Emission", {0: color, 1: gain}).outputs[0])


def pack():
    return {
        "chrome": surf(
            "01 / Silver | optical polish", (0.79, 0.84, 0.91), 1.0, 0.046, 0.105
        ),
        "bright": surf(
            "02 / Silver | diamond edge", (0.94, 0.96, 0.997), 1.0, 0.025, 0.13
        ),
        "satin": surf("03 / Silver | brushed alloy", (0.452, 0.494, 0.575), 1.0, 0.165),
        "dark": surf("04 / Anodized titanium", (0.044, 0.06, 0.083), 0.91, 0.196),
        "seal": surf("05 / Cut gasket", (0.0045, 0.0062, 0.009), 0.02, 0.52),
        "glass": surf(
            "06 / Solar smoke", (0.004, 0.0105, 0.022), 0.38, 0.06, 0.54, {"IOR": 1.68}
        ),
        "tire": surf("07 / Winter compound", (0.016, 0.018, 0.022), 0.0, 0.56),
        "light": lamp("08 / Tungsten pearl", (1, 0.927, 0.785), 6.5),
        "amber": lamp("09 / Sidelight", (1, 0.28, 0.045), 2.2),
        "red": lamp("10 / Position light", (1, 0.005, 0.004), 1.65),
        "cabin": surf("11 / Nubuck", "d8b78a", 0.0, 0.42),
    }


def obj(name, data):
    o = bpy.data.objects.new(name, data)
    S.collection.objects.link(o)
    return o


def skin(o, m, smooth=True):
    if m is not None:
        for item in m if isinstance(m, (tuple, list)) else [m]:
            o.data.materials.append(item)
    if smooth and hasattr(o.data, "polygons"):
        o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
    return o


def mesh(name, vs, fs, m, smooth=True, reverse=False):
    me = bpy.data.meshes.new(name)
    if reverse:
        fs = [f[::-1] for f in fs]
    me.from_pydata(vs, [], fs)
    me.update()
    return skin(obj(name, me), m, smooth)


def quads(name, vs, fs, m, smooth=True):
    me = bpy.data.meshes.new(name)
    vs = np.ascontiguousarray(vs, dtype=np.float32).reshape(-1, 3)
    fs = np.ascontiguousarray(fs, dtype=np.int32)
    me.vertices.add(len(vs))
    me.vertices.foreach_set("co", vs.ravel())
    me.loops.add(fs.size)
    me.loops.foreach_set("vertex_index", fs.ravel())
    me.polygons.add(len(fs))
    me.polygons.foreach_set(
        "loop_start", np.arange(0, fs.size, fs.shape[1], dtype=np.int32)
    )
    me.update()
    return skin(obj(name, me), m, smooth)


def grid(name, coords, m, reverse=False, loop_u=False, loop_v=False, smooth=True):
    # Normal is d/du cross d/dv. Index coordinates as [v, u].
    c = np.asarray(coords, dtype="f")
    ny, nx = c.shape[:2]
    idx = np.arange(nx * ny, dtype="i").reshape(ny, nx)
    if loop_u:
        idx = np.concatenate([idx, idx[:, 0:1]], axis=1)
    if loop_v:
        idx = np.concatenate([idx, idx[0:1]], axis=0)
    fs = np.stack(
        [idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], axis=-1
    ).reshape(-1, 4)
    return quads(name, c, fs[:, ::-1] if reverse else fs, m, smooth)


def attr(o, name, val, typ="FLOAT"):
    a = o.data.attributes.new(name, typ, "POINT")
    a.data.foreach_set(
        "vector" if typ == "FLOAT_VECTOR" else "value",
        np.ascontiguousarray(val, "f").ravel(),
    )


def sweep(name, fn, mu, mv, m, **kw):
    tu = mu + 1 - int(kw.get("loop_u", False))
    tv = mv + 1 - int(kw.get("loop_v", False))
    return grid(
        name, [[fn(i / mu, j / mv) for i in range(tu)] for j in range(tv)], m, **kw
    )


def cable(name, pts, r, m, close=False, res=2):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions = "3D"
    c.resolution_u = 1
    c.bevel_depth = r
    c.bevel_resolution = res
    c.use_fill_caps = True
    groups = pts if isinstance(pts[0][0], (tuple, V, list, np.ndarray)) else [pts]
    for path in groups:
        p = c.splines.new("POLY")
        p.points.add(len(path) - 1)
        p.use_cyclic_u = close
        p.points.foreach_set(
            "co",
            np.column_stack((np.array(path, "f"), np.ones(len(path), "f"))).ravel(),
        )
    return skin(obj(name, c), m)


def orient(o, axis):
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = V(axis).to_track_quat("Z", "Y")
    return o


def path_frame(n):
    n = V(n).normalized()
    u = n.cross(Y if abs(n.y) < 0.92 else Z).normalized()
    return u, n.cross(u).normalized()


def loop(c, n, r, seg=40):
    u, v = path_frame(n)
    c = V(c)
    return [
        c + r * (u * cos(a * tau / seg) + v * sin(a * tau / seg)) for a in range(seg)
    ]


def rod(name, a, b, r, m, n=16, rb=None, bevel=0):
    a, b = V(a), V(b)
    d = b - a
    verts = loop(a, d, r, n) + loop(b, d, rb if rb != None else r, n)
    fs = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    fs.extend([tuple(reversed(range(n))), tuple(range(n, 2 * n))])
    o = mesh(name, verts, fs, m)
    for j in [-1, -2]:
        o.data.polygons[j].use_smooth = False
    if bevel:
        round_edges(o, bevel)
    return o


def ring(name, c, n, r, w, m, res=60):
    return cable(name, loop(c, n, r, res), w, m, True)


def egg(name, p, size, m, q=20):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=q, ring_count=max(6, q // 2), radius=1, location=p
    )
    o = bpy.context.object
    o.name = name
    o.scale = (size, size, size) if isinstance(size, (float, int)) else size
    return skin(o, m)


def round_edges(o, w, segments=3, normals=False):
    b = o.modifiers.new("Edge radius", "BEVEL")
    b.width = w
    b.segments = segments
    b.limit_method = "ANGLE"
    b.angle_limit = 0.48
    b.harden_normals = True
    if normals:
        o.modifiers.new("Panel normals", "WEIGHTED_NORMAL")
    return o


def block(name, centre, size, m, fillet=0.0, segments=3):
    w, d, h = [v * 0.5 for v in size]
    vs = [
        (w * x, d * y, h * z)
        for z in (-1, 1)
        for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ]
    fs = [(3, 2, 1, 0), (4, 5, 6, 7)] + [
        (i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)
    ]
    o = mesh(name, vs, fs, m, False)
    o.location = centre
    if fillet:
        round_edges(o, fillet, segments, True)
    return o


def pchip(nodes):
    xs = np.array([row[0] for row in nodes])
    ys = np.array([row[1:] for row in nodes])
    spans = np.diff(xs)
    delta = np.diff(ys, axis=0) / spans[:, None]
    slopes = [delta[0]]
    for i in range(1, len(nodes) - 1):
        a, b = delta[i - 1], delta[i]
        wa = 2 * spans[i] + spans[i - 1]
        wb = 2 * spans[i - 1] + spans[i]
        slopes.append(
            np.where(
                a * b > 0,
                (wa + wb) * a * b / np.where(a * b > 0, wa * b + wb * a, 1.0),
                0,
            )
        )
    slopes = np.array(slopes + [delta[-1]])

    def fn(x):
        j = min(max(np.searchsorted(xs, x) - 1, 0), len(xs) - 2)
        k = spans[j]
        t = (x - xs[j]) / k
        return ys[j] + t * (
            k * slopes[j]
            + t
            * (
                (3 - 2 * t) * (ys[j + 1] - ys[j])
                - k * ((2 - t) * slopes[j] + (1 - t) * slopes[j + 1])
            )
        )

    return fn
