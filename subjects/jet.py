"""Osprey Pass, polished long-range business jet. Metres measured from the radome."""

from silver import *
from functools import lru_cache

# y, half-width, roof, keel. Stations fit a continuous pressure tube
# with a lower nose, tapering to a higher auxiliary-power outlet.
NOSE = -14.0
STATIONS = [
    (0, 0.004, -0.563, -0.571),
    (0.04, 0.092, -0.497, -0.651),
    (0.20, 0.269, -0.374, -0.803),
    (0.68, 0.537, -0.046, -1.045),
    (1.14, 0.772, 0.252, -1.178),
    (1.76, 1.019, 0.644, -1.295),
    (2.48, 1.208, 1.098, -1.363),
    (3.25, 1.322, 1.349, -1.347),
    (4.17, 1.402, 1.445, -1.37),
    (5.64, 1.431, 1.472, -1.376),
    (7.4, 1.431, 1.472, -1.376),
    (10.8, 1.431, 1.472, -1.376),
    (14.4, 1.431, 1.472, -1.376),
    (17.7, 1.429, 1.465, -1.362),
    (19.3, 1.407, 1.402, -1.26),
    (21.4, 1.266, 1.303, -0.94),
    (23.4, 0.986, 1.282, -0.564),
    (25.6, 0.657, 1.304, -0.087),
    (27.09, 0.412, 1.251, 0.362),
    (28.26, 0.223, 1.16, 0.726),
    (28.48, 0.191, 1.133, 0.762),
]


def fair(rows, steps=28):
    # Quadratic derivatives shared across porthole edges and cockpit frame.
    u = np.linspace(0, len(rows) - 1, (len(rows) - 1) * steps + 1)
    x = np.clip(np.floor(u).astype("i"), 0, len(rows) - 2)
    t = (u - x)[:, None]
    a = np.array(rows)
    b = np.concatenate(([a[0] * 2 - a[1]], a, [a[-1] * 2 - a[-2]]))
    pts = (
        (1 - t) ** 3 * b[x]
        + (4 - 6 * t * t + 3 * t**3) * b[x + 1]
        + (1 + 3 * t + 3 * t * t - 3 * t**3) * b[x + 2]
        + t**3 * b[x + 3]
    ) / 6
    return pts.T.copy()


P = fair(STATIONS, 64)


@lru_cache(maxsize=8192)
def station(l):
    return tuple(float(np.interp(l, P[0], g)) for g in P[1:])


def fuselage(l, theta, gap=0):
    w, h, d = station(l)
    z = (h + d) * 0.5 + ((h - d) * 0.5 + gap) * cos(theta)
    # Oval shoulders fold into the wing saddle, no secondary overlapping sphere.
    f = math.exp(-(((l - 14.63) / 4.45) ** 4))
    t = ease(-cos(theta), -0.06, 0.81)
    z -= f * t * 0.512
    x = (w + gap + f * t * 0.476) * sin(theta)
    return x, NOSE + l, z


def rounded(rect, r, n=6, side=9):
    # A closed path with small arcs and a dense sample along every straight edge.
    u0, v0, u1, v1 = rect
    arr = []
    for i, (x, y) in enumerate(
        ((u1 - r, v1 - r), (u0 + r, v1 - r), (u0 + r, v0 + r), (u1 - r, v0 + r))
    ):
        angle = i * math.pi / 2
        for j in range(n + 1):
            a = angle + j / n * math.pi / 2
            arr.append((x + cos(a) * r, y + sin(a) * r))
    res = []
    for k, p in enumerate(arr):
        res.append(p)
        if (k + 1) % (n + 1) == 0:
            x, y = arr[(k + 1) % len(arr)]
            res.extend(
                (p[0] + (x - p[0]) * u / side, p[1] + (y - p[1]) * u / side)
                for u in range(1, side)
            )
    return res


def insert(name, uv, mp, m, sign=1, centre=(0.5, 0.5), rings=10):
    verts = []
    faces = []
    n = len(uv)
    for i in range(1, rings + 1):
        sc = i / rings
        for u, v in uv:
            verts.append(
                mp(centre[0] + sc * (u - centre[0]), centre[1] + sc * (v - centre[1]))
            )
    verts.append(mp(*centre))
    for j in range(n):
        faces.append((len(verts) - 1, j, (j + 1) % n))
        for i in range(rings - 1):
            a = n * i + j
            b = n * i + (j + 1) % n
            faces.append((a, a + n, b + n, b))
    return mesh(name, verts, faces, m, True, sign < 0)


def cockpit(sign, M):
    # Azimuthal projections of the front and cheek windshields, with wraps
    # constrained to the pressure shell at all four corners.
    s = sign
    for j in range(2):

        def point(u, v, h=0.016):
            if not j:
                a0 = 0.038
                a1 = 0.843 - 0.137 * v
                a = a0 + (a1 - a0) * u
                l0 = 1.867 + 0.602 * u * u
                l1 = 2.893 + 0.528 * u * u
            else:
                a0 = 0.871 - 0.135 * v
                a1 = 1.18 - 0.176 * v
                a = a0 + (a1 - a0) * u
                l0 = 2.523 + 1.316 * u
                l1 = 3.511 + 0.954 * u
            return fuselage(l0 + (l1 - l0) * v, s * a, h)

        for i, (pad, off, m) in enumerate(
            (
                (-0.022, 0.006, "dark"),
                (0.0, 0.012, "satin"),
                (0.048, 0.021, "seal"),
                (0.064, 0.029, "glass"),
            )
        ):
            rim = rounded((pad, pad, 1 - pad, 1 - pad), 0.071 - 0.012 * i, 7, 14)
            insert(
                "Gulf / cockpit • " + m,
                rim,
                lambda u, v: point(u, v, off),
                M[m],
                s,
                rings=18,
            )
        cable(
            "Gulf / polished reveal",
            [
                point(a, b, 0.021)
                for a, b in rounded((0.014, 0.014, 0.986, 0.986), 0.074)
            ],
            0.008,
            M["bright"],
            True,
        )
        if j == 0:
            pts = [
                point(0.145 + 0.73 * i / 18, 0.135 + 0.04 * sin(i * 0.175), 0.044)
                for i in range(19)
            ]
            cable("Gulf / wiper blade", pts, 0.012, M["seal"])
            rod(
                "Gulf / wiper arm",
                point(0.794, -0.097, 0.052),
                pts[9],
                0.011,
                M["dark"],
            )
        seam = [
            point(a, b, 0.033) for a, b in rounded((0.025, 0.025, 0.975, 0.975), 0.058)
        ]
        for k in range(0, len(seam), 3):
            egg("Gulf / retainer", seam[k], 0.010, M["dark"], 8)

    # Long compound curved cabin door bounded by two hairlines.
    def outline(l, w, t, h, r):
        return [
            fuselage(l + u, s * (t + v / 1.44), 0.010)
            for u, v in rounded((-w * 0.5, -h * 0.5, w * 0.5, h * 0.5), r, 8, 12)
        ]

    for k in (0.0, 0.052):
        cable(
            "Gulf / plug door surround",
            outline(5.59, 1.015 + k, 1.445, 2.34 + k, 0.169 + k * 0.5),
            0.010,
            M["dark" if not k else "bright"],
            True,
        )
    for j in range(8):
        l = 7.31 + j * 1.427
        t = 1.442

        # Each window has four different profiles at the rim.
        def oval(a, r, b):
            return fuselage(l + 0.33 * r * cos(a), s * (t - 0.237 * r * sin(a)), b)

        shell = [
            (1.12, 0.003),
            (1.087, 0.018),
            (1.02, 0.026),
            (1.0, 0.026),
            (0.958, 0.013),
            (0.902, 0.014),
            (0.815, 0.022),
            (0.39, 0.028),
            (0.018, 0.029),
        ]
        vs = [[oval(tau * i / 56, r, d) for i in range(56)] for r, d in shell]
        vs.append([oval(0, 0, 0.0295)] * 56)
        # Close the glass with a trifan at its crown.
        verts = sum(vs[:-1], []) + [vs[-1][0]]
        fs = []
        ids = []
        for n, (a, b) in enumerate(zip(shell, shell[1:])):
            for i in range(56):
                x = n * 56 + i
                y = n * 56 + (i + 1) % 56
                fs.append((x, y, y + 56, x + 56))
                ids.append((2, 0, 0, 1, 1, 3, 3, 3)[n])
        for i in range(56):
            fs.append((len(verts) - 1, 448 + i, 448 + (i + 1) % 56))
            ids.append(3)
        o = mesh(
            "Gulf / ellipse %d" % (j + 1),
            verts,
            fs,
            [M["bright"], M["seal"], M["satin"], M["glass"]],
            True,
            s < 0,
        )
        o.data.polygons.foreach_set("material_index", np.array(ids, "i"))
        if j in (4, 5):
            cable(
                "Gulf / emergency panel",
                outline(l, 1.0, 1.44, 1.022, 0.214),
                0.009,
                M["dark"],
                True,
            )
            cable(
                "Gulf / rim",
                outline(l, 1.031, 1.44, 1.049, 0.234),
                0.005,
                M["bright"],
                True,
            )

    # Lower cheatline in blued steel and thin inlaid polished silver
    def line(m, n, delta, w):
        ps = []
        for j in (0, 1):
            path = []
            for l in np.linspace(0.18, 27.8, 320):
                t = 1.655 - 0.192 * math.sin(0.154 * (l - 3.1)) - 0.12 * ease(l, 16, 21)
                path.append(
                    fuselage(
                        l,
                        s
                        * (t + delta + j * w * ease(l, 0.0, 3.75) * ease(l, 27.86, 20)),
                        0.005,
                    )
                )
            ps.append(path)
        grid(n, ps, M[m], s > 0)

    line("dark", "Gulf / shadow line", 0.016, 0.056)
    line("bright", "Gulf / inlay", 0.005, 0.011)
    for l, z in (
        (1.19, 1.14),
        (1.71, 1.883),
        (2.25, 1.692),
        (3.09, 1.577),
        (6.42, 1.68),
    ):
        p = V(fuselage(l, s * z, 0.018))
        n = V((s * sin(z), -0.24, cos(z))).normalized()
        egg("Gulf / sensor fairing", p, (0.048, 0.103, 0.04), M["satin"])
        if l < 3.1:
            rod(
                "Gulf / probe",
                p,
                p + n * 0.116 - Y * 0.116,
                0.014,
                M["bright"],
                12,
                0.008,
            )


def nacelle(s, M):
    h = V((s * 2.42, NOSE + 20.69, 0.56))

    def pt(a, l, r):
        return h + V((r * sin(a), l, r * cos(a) + l * 0.025))

    def lathe(label, profile, ma):
        grid(
            "Gulf / " + label,
            [[pt(a * tau / 112, l, r) for a in range(112)] for l, r in profile],
            M[ma],
            loop_u=True,
        )

    lathe(
        "hot section",
        [
            (2.86, 0.827),
            (3.31, 0.761),
            (3.44, 0.753),
            (3.52, 0.725),
            (3.53, 0.687),
            (3.29, 0.652),
        ],
        "dark",
    )
    lathe(
        "auxiliary exit",
        [(3.18, 0.576), (3.85, 0.435), (4.07, 0.29), (4.18, 0.08), (4.21, 0.002)],
        "satin",
    )
    shell = fair(
        [
            (0.233, 0.921),
            (0.45, 0.961),
            (1.08, 0.99),
            (1.83, 0.984),
            (2.4, 0.95),
            (2.96, 0.883),
            (3.15, 0.849),
            (3.18, 0.83),
            (3.12, 0.785),
        ],
        13,
    )
    lathe("spun cowling", list(zip(*shell)), "chrome")
    lathe(
        "scarfed lip",
        [
            (0.396, 0.756),
            (0.227, 0.75),
            (0.125, 0.757),
            (0.047, 0.776),
            (0.008, 0.802),
            (0, 0.83),
            (0.017, 0.856),
            (0.060, 0.88),
            (0.144, 0.899),
            (0.233, 0.921),
        ],
        "bright",
    )
    lathe("acoustic lining", [(0.975, 0.775), (0.64, 0.757), (0.396, 0.756)], "dark")
    lathe("fan shroud", [(1.035, 0.001), (1.036, 0.796), (0.975, 0.775)], "seal")
    lathe(
        "spinner", [(0.502, 0.004), (0.55, 0.083), (0.687, 0.147), (0.9, 0.16)], "satin"
    )
    for j in range(24):

        def blade(u, v):
            r = 0.138 + 0.63 * u
            return pt(
                tau * j / 24 - 0.292 * u + 0.21 * v + 0.067 * sin(pi * u),
                0.845 + 0.09 * u - 0.158 * v + 0.038 * v * v,
                r,
            )

        sweep("Gulf / fan", blade, 9, 4, M["satin"] if j % 3 else M["dark"])
    for l, r in ((0.235, 0.923), (0.92, 0.983), (2.43, 0.949), (3.10, 0.856)):
        cable(
            "Gulf / ring seal",
            [pt(tau * i / 96, l, r) for i in range(96)],
            0.0062,
            M["dark"],
            True,
        )
    for a in [1.139, 2.608]:
        cable(
            "Gulf / inspection lap",
            [pt(a, l, r + 0.0021) for l, r in zip(*shell[:, :-20])],
            0.006,
            M["satin"],
        )

    # Shallow pylon with a returned leading edge.
    def pylon(u, v):
        phi = tau * u
        rad = 0.5 * (1 - cos(phi))
        return (
            s * (0.82 + 1.62 * v),
            NOSE + 20.41 + v * 2.79 + rad * (4.1 - v * 2.59),
            0.375 + 0.25 * v + 0.183 * sin(phi) * (1 - 0.48 * rad),
        )

    sweep("Gulf / engine pylon", pylon, 48, 15, M["chrome"], reverse=s > 0, loop_u=True)


def wing(s, M, tail=False):
    if tail:
        stations = [
            (0, 25.48, 4.816, 4.19, 0.219, 0),
            (1.0, 26.21, 3.95, 4.228, 0.155, 0.014),
            (4.10, 28.67, 1.635, 4.31, 0.079, 0.03),
            (5.18, 29.51, 0.901, 4.39, 0.046, 0.062),
            (5.23, 29.65, 0.705, 4.4, 0.022, 0.086),
        ]
    else:
        stations = [
            (0.28, 9.02, 9.225, -0.9, 0.526, 0),
            (1.85, 10.16, 8.301, -0.823, 0.49, 0.01),
            (4.0, 11.9, 6.61, -0.738, 0.337, 0.012),
            (6.11, 13.55, 5.31, -0.636, 0.254, 0.043),
            (8.75, 15.63, 4.09, -0.464, 0.21, 0.07),
            (11.0, 17.51, 2.927, -0.27, 0.158, 0.093),
            (13.45, 19.505, 1.868, 0.033, 0.092, 0.135),
            (14.13, 20.04, 1.621, 0.147, 0.075, 0.245),
            (14.364, 20.265, 1.540, 0.269, 0.072, 0.672),
            (14.51, 20.533, 1.405, 0.522, 0.068, 1.071),
            (14.746, 21.126, 1.118, 1.137, 0.051, 1.184),
            (15.182, 22.245, 0.515, 2.196, 0.023, 1.184),
        ]
    data = fair(stations, 12)

    def foil(i, a, skin=0):
        x, l, ch, z, t, b = data[:, i]
        k = (1 - cos(a)) * 0.5
        skinz = t * sin(a) * (1.32 - 1.26 * k + 0.12 * k * k) + skin
        return (
            s * (x - sinz(skinz, b)),
            NOSE + l + k * ch,
            z + cos(b) * skinz + ch * (0.019 * sin(pi * k) - 0.025 * k),
        )

    def sinz(z, b):
        return z * sin(b)

    slices = data.shape[1]
    o = grid(
        "Gulf / tailplane" if tail else "Gulf / swept wing",
        [[foil(i, tau * j / 100) for j in range(100)] for i in range(slices)],
        [M["chrome"], M["bright"], M["satin"]],
        reverse=s > 0,
        loop_u=True,
    )
    idx = np.arange(len(o.data.polygons), dtype="i") % 100
    o.data.polygons.foreach_set(
        "material_index",
        np.where((idx < 8) | (idx >= 92), 1, np.where(abs(idx - 50) < 3, 2, 0)).astype(
            "i"
        ),
    )
    mesh(
        "Gulf / tip",
        [foil(-1, tau * j / 100) for j in range(100)],
        [list(range(100))],
        M["satin"],
        False,
        s < 0,
    )
    last = slices - 1 if tail else 87
    for k in [0.096, 0.72, 0.957]:
        a = math.acos(1 - 2 * k)
        for sn in (-1, 1):
            cable(
                "Gulf / panel split",
                [foil(i, sn * a, sn * 0.0025) for i in range(3, last)],
                0.006,
                M["dark" if k > 0.69 else "satin"],
            )
    for j in [8, 34] if tail else [17, 32, 46, 59, 73, 83]:
        cable(
            "Gulf / control end",
            [foil(j, a, 0.001) for a in np.linspace(2.02, 2 * pi - 2.02, 38)],
            0.006,
            M["dark"],
        )
        if not tail and j < 70:
            centre = V(foil(j, 4.41))
            centre.z -= 0.05
            egg("Gulf / flap runner", centre, (0.09, 0.75, 0.142), M["chrome"], 24)
    if not tail:
        lamppt = V(foil(82, 0))
        egg("Gulf / nav", lamppt, (0.077, 0.06, 0.05), M["red" if s == 1 else "light"])
        egg("Gulf / root strobe", foil(17, 0), (0.18, 0.056, 0.064), M["light"])


def fin(M):
    # Swept dorsal fairing and a tapering stabiliser intersect at a second body.
    profile = fair(
        [
            (0.875, 21.0, 6.6, 0.302),
            (1.16, 21.69, 6.06, 0.318),
            (1.46, 22.53, 5.41, 0.287),
            (1.81, 23.292, 4.877, 0.25),
            (2.78, 24.313, 4.169, 0.227),
            (3.87, 25.24, 3.272, 0.214),
            (4.357, 25.61, 3.02, 0.175),
            (4.612, 25.951, 2.732, 0.108),
            (4.741, 26.321, 2.177, 0.011),
        ],
        12,
    )

    def p(i, a):
        z, y, l, w = profile[:, i]
        k = (1 - cos(a)) * 0.5
        return (w * sin(a) * (1.18 - k), NOSE + y + k * l, z)

    grid(
        "Gulf / rudder",
        [[p(i, tau * j / 80) for j in range(80)] for i in range(profile.shape[1])],
        M["chrome"],
        loop_u=True,
    )
    for sign in (-1, 1):
        cable(
            "Gulf / rudder hinge",
            [p(i, sign * 2.12) for i in range(37, 76)],
            0.012,
            M["dark"],
        )
    egg(
        "Gulf / fairing",
        (0.0, NOSE + 27.731, 4.245),
        (0.295, 1.958, 0.41),
        M["chrome"],
        48,
    )
    egg(
        "Gulf / anti-collision beacon",
        (0.0, NOSE + 26.574, 4.701),
        (0.052, 0.12, 0.058),
        M["red"],
    )
    for s in (-1, 1):
        wing(s, M, True)


def build(M):
    ys = np.unique(
        np.concatenate((np.linspace(0, 28.48, 317), np.geomspace(0.001, 4.0, 68)))
    )
    grid(
        "Gulf / monocoque",
        [[fuselage(l, i * tau / 164) for i in range(164)] for l in ys],
        M["chrome"],
        loop_u=True,
    )
    rod(
        "Gulf / outlet",
        (0, NOSE + 28.4, 0.946),
        (0, NOSE + 28.491, 0.946),
        0.169,
        M["seal"],
        48,
    )
    M["glass"] = surf(
        "Gulf / midnight solar film",
        (0.0017, 0.004, 0.011),
        0.72,
        0.093,
        0.18,
        {"IOR": 1.38},
    )
    for side in (1, -1):
        cockpit(side, M)
        nacelle(side, M)
        wing(side, M)
    fin(M)
    for l in (1.067, 22.48, 26.63):
        cable(
            "Gulf / splice",
            [fuselage(l, i * tau / 136, 0.003) for i in range(136)],
            0.004,
            M["satin"],
            True,
        )
    for l in (5.52, 6.72, 7.53, 8.01, 8.656, 14.71, 18.32):
        p = V(fuselage(l, 0, 0.001))
        egg("Gulf / patch antenna", p, (0.126, 0.156, 0.032), M["satin"])
    for l in (9.57, 15.96):
        p = V(fuselage(l, 0, 0.041))
        o = block("Gulf / blade antenna", p, (0.024, 0.191, 0.32), M["chrome"], 0.011)
        o.rotation_euler.x = -0.526
    egg(
        "Gulf / satellite radome",
        (0.0, 5.091, 1.34),
        (0.541, 1.018, 0.185),
        M["chrome"],
        48,
    )
