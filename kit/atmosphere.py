"""Integrate the sky in the view basis and use it for every class of ray."""

from silver import *
import subprocess
import struct


def update(shot, cfg, im, offset):
    sun = cfg["sun_dir"]
    mode, x, y, cloud_cover = cfg["weather"]
    w = shot["sky_width"]
    h = int(0.83 * w)
    params = [
        w,
        h,
        mode,
        sun.dot(cfg["right"]),
        sun.dot(cfg["forward"]),
        sun.z,
        x + offset[0],
        y + offset[1],
        shot["step"],
        cloud_cover,
        shot["threads"],
        "-",
    ]
    if shot["sky_binary"]:
        pixels = subprocess.run(
            [shot["sky_binary"], *map(str, params)], check=True, stdout=subprocess.PIPE
        ).stdout
        if len(pixels) != 8 + w * h * 12 or struct.unpack_from("ii", pixels) != (w, h):
            raise RuntimeError("Incomplete atmospheric integration")
        rgb = np.frombuffer(pixels, "f", offset=8).reshape(h, w, 3)
    else:
        # The analytic fallback keeps the horizon and two-tone return.
        # It is for checking forms when a C++ compiler is unavailable.
        altitude = np.tan(np.linspace(-1, 1, h) * np.arctan(pi * 0.5 * 2.4)) / 2.4
        r = (np.tanh(2.3 * altitude) + 1) * 0.5
        band = np.exp(-(((altitude - 0.006) / 0.079) ** 2))
        low, high, sunrise = (
            np.array((0.095, 0.149, 0.226)),
            np.array((0.036, 0.101, 0.248)),
            np.array((1.85, 1.14, 0.76)),
        )
        rgb = (low + (high - low) * r[:, None] + sunrise * band[:, None])[:, None, :]
    rgba = np.ones((h, w, 4), "f")
    rgba[:, :, :3] = rgb
    if im is None:
        im = bpy.data.images.new(
            "Sky / scattering integrals",
            width=w,
            height=h,
            float_buffer=True,
            alpha=False,
            is_data=True,
        )
        im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.update_tag()
    return im


def build(shot, cfg):
    air = update(shot, cfg, None, cfg["initial_eye"])
    w = bpy.data.worlds.new("Skylight")
    w.use_nodes = True
    w.node_tree.nodes.clear()
    bpy.context.scene.world = w
    d = vector(w, "MULTIPLY", node(w, "TexCoord").outputs["Normal"], (-1.0, -1.0, -1.0))
    x = vector(w, "DOT_PRODUCT", d, cfg["right"])
    y = vector(w, "DOT_PRODUCT", d, cfg["forward"])
    z = axis(w, d, 2)
    yaw = op(w, "ARCTAN2", x, y)
    alt = op(w, "ARCSINE", z)
    u = op(
        w,
        "MULTIPLY_ADD",
        op(w, "ARCTANGENT", mul(w, yaw, 4.0)),
        0.5 / math.atan(pi * 4.0),
        0.5,
    )
    v = op(
        w,
        "MULTIPLY_ADD",
        op(w, "ARCTANGENT", mul(w, alt, 2.4)),
        0.5 / math.atan(pi * 0.5 * 2.4),
        0.5,
    )
    col = node(
        w,
        "TexImage",
        {0: node(w, "CombineXYZ", {0: u, 1: v}).outputs[0]},
        image=air,
        extension="EXTEND",
        interpolation="Linear",
    ).outputs[0]
    intensity = cfg["sky"]
    if cfg.get("polarizer", 0.0):
        # Variable polarizer on the taking lens. Weight the sky in the
        # plane orthogonal to the sun, preserving mostly neutral cloud.
        cosdir = vector(w, "DOT_PRODUCT", d, cfg["sun_dir"])
        costwo = mul(w, cosdir, cosdir)
        rayleigh = op(
            w, "DIVIDE", add(w, 1.0, mul(w, costwo, -1.0)), add(w, 1.0, costwo)
        )
        c = node(w, "SeparateXYZ", {0: col})
        light = op(w, "DIVIDE", c.outputs[0], add(w, c.outputs[2], 0.001))
        blue = atob(w, light, 0.857, 0.37, 0.0, 1.0)
        camera = node(w, "LightPath").outputs["Is Camera Ray"]
        effect = mul(w, rayleigh, mul(w, blue, camera))
        intensity = mul(w, intensity, add(w, 1.0, mul(w, effect, -cfg["polarizer"])))
    node(
        w, "OutputWorld", {0: node(w, "Background", {0: col, 1: intensity}).outputs[0]}
    )
