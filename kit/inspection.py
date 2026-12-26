"""Pick surface witnesses, project them under a new camera, inspect topology."""

from silver import *
from bpy_extras.object_utils import world_to_camera_view


def initial_points(s, root, cam, marks):
    # Store measuring points in object space. These are only search
    # centres for the lens, never permission to put light on a dark pixel.
    dg = bpy.context.evaluated_depsgraph_get()
    corners = cam.data.view_frame(scene=s)
    eye = cam.matrix_world.translation
    points = []
    for x, y, sz, power in marks:
        found = None
        for radius in [0.0, 0.003, 0.008, 0.014, 0.023, 0.033]:
            for k in range(8 if radius else 1):
                a = x + radius * cos(tau * k / 8)
                b = y + radius * sin(tau * k / 8) * 70 / 99
                direction = (
                    corners[2]
                    .lerp(corners[1], a)
                    .lerp(corners[3].lerp(corners[0], a), 1.0 - b)
                )
                ray = cam.matrix_world.to_3x3() @ direction.normalized()
                hit, point, normal, fi, obj, _ = s.ray_cast(dg, eye, ray)
                if hit and obj.pass_index == 1:
                    found = root.matrix_world.inverted() @ point
                    break
            if found is not None:
                break
        if found is None:
            found = root.matrix_world.inverted() @ (
                eye + ray * cam.data.dof.focus_distance
            )
        points.append((found, sz, power))
    return points


def project(s, root, cam, points):
    matches = []
    for coord, scale, power in points:
        u, v, z = world_to_camera_view(s, cam, root.matrix_world @ coord)
        matches.append((round(float(u), 7), round(float(1 - v), 7), scale, power))
    return matches


def wire(pieces, width):
    m = mat("Inspection / triangulation")
    wire = node(
        m, "Wireframe", {"Size": max(0.31, 0.306 * width / 700)}, use_pixel_size=True
    ).outputs[0]
    # An emission pair keeps dense topology legible on unlit faces.
    shade = node(m, "Emission", {0: (0.0028, 0.007, 0.019), 1: 1.0}).outputs[0]
    line = node(m, "Emission", {0: (0.144, 0.391, 0.618), 1: 1.0}).outputs[0]
    out(m, node(m, "MixShader", {0: wire, 1: shade, 2: line}).outputs[0])
    for ob in pieces:
        for k in ob.material_slots:
            k.material = m
