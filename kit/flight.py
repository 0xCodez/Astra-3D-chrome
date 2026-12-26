"""Tracking cameras and airframes. Metres, seconds, intrinsic Euler angles.
The chase camera and the aircraft run at 40% on the timeline. No frame history is needed.
"""

import math
from silver import *

FPS = 24
TIME_RATE = 0.4
FRAMES = 240
REF = 120
JET_SPEED = 220.0
AIR_UNIT = 907.0


def bell(x, c, s):
    return math.exp(-0.5 * ((x - c) / s) ** 2)


def orbit(
    cfg,
    cam,
    azimuth,
    rise,
    scale,
    roll,
    shift,
    heading=0.0,
    bias=(0, 0, 0),
    move=(0, 0, 0),
):
    # Camera and subject turn as a formation. Dolly about the aim, not zero.
    pivot = cfg["target"]
    ref = cfg["origin"] - pivot
    follow = Quaternion(Z, radians(heading))
    v = (Quaternion(Z, radians(azimuth)) @ ref) * scale + Z * rise
    origin = follow @ (pivot + v) + V(move)
    target = follow @ (pivot + V(bias)) + V(move)
    cam.location = origin
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = (target - origin).to_track_quat("-Z", "Y") @ Quaternion(
        Z, radians(cfg["roll"] + roll)
    )
    cam.data.shift_x = cfg["shift"][0] + shift[0]
    cam.data.shift_y = cfg["shift"][1] + shift[1]
    cam.data.dof.focus_distance = (
        (target - origin).length * cfg.get("focus", ref.length) / ref.length
    )


def offset(cfg, index):
    t = TIME_RATE * (index - REF) / FPS
    angular = 9.81 * math.tan(radians(24.5)) / JET_SPEED
    h = t * angular
    travel = V(((1.0 - cos(h)), -sin(h), 0.0)) * (JET_SPEED / angular)
    return (travel.dot(cfg["right"]) / AIR_UNIT, travel.dot(cfg["forward"]) / AIR_UNIT)


class Jet:
    def __init__(self, shot, cfg, cam, root, pieces):
        from subjects import jet

        self.shot = shot
        self.cfg = cfg
        self.cam = cam
        self.root = root
        self.groups = []
        shafts = {}
        real_blur = shot["pass"] == "portrait" and cfg.get("rotor_blur", True)
        if real_blur:
            scene = bpy.context.scene
            scene.render.use_motion_blur = True
            scene.render.motion_blur_shutter = 0.5
        # Broad diffuse return at the leading edge, a dark well and centre.
        # Muted wing polish preserves the shape of the mirrored windows.
        alloy = surf(
            "Titanium / exposed blade", (0.74, 0.822, 0.924), 0.323, 0.297, 0.04
        )
        inner = surf("Titanium / fan shadow", (0.255, 0.309, 0.389), 0.49, 0.26)
        cone = surf("Titanium / spinner nose", (0.91, 0.934, 0.98), 0.523, 0.222, 0.144)
        skin = surf("Aircraft / wing roll", (0.744, 0.802, 0.887), 0.948, 0.174, 0.045)
        for ob in pieces:
            if ob.name.startswith("Gulf / swept wing") and shot["pass"] == "portrait":
                ob.material_slots[0].material = skin
            elif ob.name.startswith("Gulf / spinner") and shot["pass"] == "portrait":
                ob.material_slots[0].material = cone
            elif ob.name.startswith("Gulf / fan") and "shroud" not in ob.name:
                p = ob.data.vertices[0].co
                side = -1 if p.x < 0 else 1
                center = V((side * 2.42, jet.NOSE + 20.69, 0.56))
                if shot["pass"] == "portrait":
                    ob.material_slots[0].material = (
                        inner
                        if "Anodized" in ob.material_slots[0].material.name
                        else alloy
                    )
                if real_blur:
                    if side not in shafts:
                        shaft = obj("Live shaft", None)
                        shaft.parent = root
                        shaft.location = center
                        rpm = (65.43 + side * 0.09) * TIME_RATE * tau / FPS
                        shaft.driver_add(
                            "rotation_euler", 1
                        ).driver.expression = f"(frame-120)*{rpm:.12f}"
                        shafts[side] = shaft
                    ob.parent = shafts[side]
                    ob.location = -center
                    ob.cycles.motion_steps = 3
                else:
                    self.groups.append((ob, side, center, ob.matrix_basis.copy()))
        if shot["pass"] == "portrait":
            # A broad, cool return from the open side of the cloud sea.
            # Light linking limits that return to the deep engine recess.
            pupils = bpy.data.collections.new("Fan wells / cloud return")
            for ob in pieces:
                if ob.name.startswith(
                    ("Gulf / fan", "Gulf / spinner", "Gulf / acoustic lining")
                ):
                    pupils.objects.link(ob)
            for side in (-1, 1):
                center = V((side * 2.42, jet.NOSE + 20.69, 0.56))
                light = bpy.data.lights.new("Nacelle / sky return", "AREA")
                light.shape = "DISK"
                light.size = 1.44
                light.color = (0.767, 0.884, 1.0)
                light.energy = cfg.get("rim_bounce", 6.8)
                bounce = obj(light.name, light)
                bounce.parent = root
                bounce.location = center + V((0.495, -1.245, 0.61))
                bounce.rotation_euler = (
                    (center - bounce.location).to_track_quat("-Z", "Y").to_euler()
                )
                bounce.light_linking.receiver_collection = pupils
        self.im = bpy.data.images.get("Sky / scattering integrals")
        self.eye = cfg.get("initial_eye")
        self.wing = []
        for ob in pieces:
            if ob.type == "MESH" and ob.name.startswith(
                ("Gulf / swept wing", "Gulf / flap runner", "Gulf / winglet")
            ):
                co = np.empty(len(ob.data.vertices) * 3, "f")
                ob.data.vertices.foreach_get("co", co)
                co.shape = (-1, 3)
                influence = (
                    np.maximum(0.0, np.abs(co[:, 0] + ob.location.x) - 2.2) / 13.0
                ) ** 2
                self.wing.append((ob, co, influence))

    def pose(self, i):
        f = (i - REF) / 120
        clock = (i - REF) * TIME_RATE / FPS
        t = i / FPS
        cfg = self.cfg
        h = math.degrees(clock * 9.81 * math.tan(radians(24.5)) / JET_SPEED)
        roll = (
            cfg["bank"]
            - 7.13 * (1.0 - ease(i, 1, 120))
            + 2.38 * ease(i, 121, 186)
            - 2.97 * ease(i, 185, 262)
        )
        pitch = 0.32 * sin(f * 2.15) + 0.087 * sin(f * 5.343)
        self.root.rotation_euler = (radians(pitch), radians(roll), radians(h))
        drift = V((0.126 * sin(f * 2.0), 0.087 * sin(f * 1.6), 0.15 * sin(f * 2.55)))
        self.root.location = drift
        orbit(
            cfg,
            self.cam,
            2.86 * sin(f * 1.26),
            -0.937 * f,
            1.0 - 0.037 * f + 0.024 * f * f,
            1.66 * sin(f * 1.58),
            (-0.0213 * f - 0.007 * f * f, -0.0135 * f),
            h,
            bias=(0, -0.081 * f, 0.036 * sin(2.64 * f)),
            move=0.48 * drift,
        )
        # Assign the integrated rotor angle modulo a revolution at each
        # exposure. The effective incidence and near-uniform disc dominate.
        for ob, side, center, base in self.groups:
            ang = (clock * (65.43 + side * 0.09) * tau) % tau
            ob.matrix_basis = (
                Matrix.Translation(center)
                @ Matrix.Rotation(ang, 4, "Y")
                @ Matrix.Translation(-center)
                @ base
            )
        for ob, co, k in self.wing:
            delta = (
                0.031 * sin(7.22 * clock)
                + 0.022 * sin(3.84 * clock)
                + 0.015 * math.sin(12.0 * clock)
            )
            p = co.copy()
            p[:, 2] += delta * k
            ob.data.vertices.foreach_set("co", p.ravel())
            ob.data.update()
        eye = offset(cfg, i)
        if self.im and eye != self.eye and not cfg.get("hold_air"):
            import atmosphere

            atmosphere.update(self.shot, cfg, self.im, eye)
            self.eye = eye
        return dict(
            clock=clock, bank=roll, heading=h, air=eye, travel=JET_SPEED * clock
        )
