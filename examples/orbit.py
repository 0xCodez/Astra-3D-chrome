"""Local lighting gauge. Replace its geometry and rig before making your film.

Units are metres. The camera looks along +Y, Z points up. Every exposure is
a function of its frame number, including when the sequence is rendered in reverse.
"""

import math

import numpy as np
from mathutils import Quaternion
from silver import V, Y, Z, grid


def build(materials):
    """Return nothing. Only objects added during build receive the hero mask."""
    # A rounded triangular section is especially sensitive to a bad horizon.
    phase = np.linspace(0.0, math.tau, 256, endpoint=False)
    v = np.linspace(0.0, math.tau, 80, endpoint=False)
    theta = phase[:, None]
    phi = v[None, :]
    radius = 0.625 + 0.052 * np.cos(3 * theta + 0.22)
    theta_roll = 2 * theta + 0.54
    cross = 0.158 * (1 - 0.115 * np.cos(3 * phi))
    # Tilt the section around the closed trajectory. The radial width
    # changes around the ring while the cleared centre stays open.
    run = cross * np.cos(phi) * 1.22
    depth = cross * np.sin(phi) * 0.59
    outer = radius + run * np.cos(theta_roll) - depth * np.sin(theta_roll)
    y = (
        0.144 * np.sin(3 * theta)
        + run * np.sin(theta_roll)
        + depth * np.cos(theta_roll)
    )
    coords = np.stack([outer * np.cos(theta), y, outer * np.sin(theta)], axis=-1)
    grid("Calibration / orbit", coords, materials["chrome"], loop_u=True, loop_v=True)
    # An offset optical axis and single small satellite expose self-reflection.
    from silver import egg

    egg(
        "Bearing / witness",
        (0.10, -0.022, -0.166),
        (0.121, 0.121, 0.121),
        materials["bright"],
        64,
    )


def environment(cfg):
    """Add scenery, including objects behind the lens, here."""


class Rig:
    def __init__(self, job, cfg, camera, root, parts):
        self.camera = camera
        self.root = root
        self.rate = job["style"]["fps"]

    def pose(self, frame):
        seconds = (frame - 120) / self.rate
        self.root.rotation_mode = "QUATERNION"
        self.root.rotation_quaternion = Quaternion(
            Z, 0.248 * math.sin(0.485 * seconds + 0.34)
        ) @ Quaternion(Y, 0.161 * seconds + 0.12)
        return {"seconds": seconds}
