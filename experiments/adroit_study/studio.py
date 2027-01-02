"""Render the recorded MuJoCo geometry. Run with Blender 4.3 in background mode."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index("--") + 1 :]
src, name, yaw, pitch, width, samples, *steps = args
data = json.loads(Path(src).read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = int(samples)
sc.cycles.max_bounces = 5
sc.cycles.diffuse_bounces = 2
sc.cycles.glossy_bounces = 3
sc.cycles.use_denoising = bool(getattr(bpy.app.build_options, "openimagedenoise", True))
sc.render.threads_mode = "FIXED"
sc.render.threads = 4
sc.view_settings.exposure = -0.82
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = 0.022
sc.cycles.seed = 68
sc.render.resolution_x = int(width)
sc.render.resolution_y = round(int(width) * 0.75)
sc.render.resolution_percentage = 100
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
sc.render.film_transparent = True
sc.world = bpy.data.worlds.new("Room")
sc.world.use_nodes = True
sc.world.node_tree.nodes.get("Background").inputs[0].default_value = (
    0.039,
    0.05,
    0.067,
    1,
)
focus = Vector((-0.027, -0.207, 0.206))
unit = 10


def add(name, asset, position):
    obj = bpy.data.objects.new(name, asset)
    sc.collection.objects.link(obj)
    obj.location = position
    return obj


def look(obj, target):
    obj.rotation_euler = (
        (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    )


def paint(name, rgb, m, r, coat=0.22):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    p = nt.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Metallic"].default_value = m
    p.inputs["Roughness"].default_value = r
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = 0.14
    tex = nt.nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 105
    tex.inputs["Detail"].default_value = 2
    patch = nt.nodes.new("ShaderNodeBump")
    patch.inputs["Strength"].default_value = 0.21
    patch.inputs["Distance"].default_value = 0.0009
    nt.links.new(tex.outputs["Fac"], patch.inputs["Height"])
    nt.links.new(patch.outputs["Normal"], p.inputs["Normal"])
    return mat


ivory = paint("Ivory", (0.71, 0.67, 0.60), 0.39, 0.24)
silver = paint("Palladium", (0.42, 0.5, 0.59), 0.84, 0.26)
graphite = paint("Graphite", (0.07, 0.079, 0.097), 0.88, 0.29)
warm = paint("Burnished amber", (0.92, 0.34, 0.041), 0.78, 0.26)
pen = paint("Vermilion", (0.95, 0.091, 0.01), 0.68, 0.27, 0.32)
cap = paint("Black ceramic", (0.028, 0.03, 0.034), 0.38, 0.175)


# Surface markings for the presentation only. Collision and visual geometry
# are unchanged. Thin calibrated bands are generated in local coordinates.
def bands(material, stops):
    tree = material.node_tree
    pos = tree.nodes.new("ShaderNodeTexCoord")
    xyz = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(pos.outputs["Generated"], xyz.inputs[0])
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    tree.links.new(xyz.outputs["Z"], ramp.inputs[0])
    p = tree.nodes.get("Principled BSDF")
    col = list(p.inputs["Base Color"].default_value)
    ramp.color_ramp.interpolation = "CONSTANT"
    els = ramp.color_ramp.elements
    for x in els:
        x.color = col
    for at, width, rgb in stops:
        els.new(at).color = (*rgb, 1)
        els.new(at + width).color = col
    tree.links.new(ramp.outputs[0], p.inputs["Base Color"])


black = (0.015, 0.018, 0.02)
metal = (0.79, 0.69, 0.55)
bands(
    pen,
    [
        (0.31, 0.008, black),
        (0.327, 0.004, metal),
        (0.848, 0.008, metal),
        (0.866, 0.004, metal),
        (0.948, 0.013, black),
        (0.965, 0.016, metal),
    ],
)
bands(
    warm,
    [
        (0.025, 0.037, black),
        (0.084, 0.012, metal),
        (0.92, 0.011, black),
        (0.947, 0.02, metal),
    ],
)
materials = [
    graphite,
    silver,
    ivory,
    ivory,
    graphite,
    ivory,
    ivory,
    silver,
    ivory,
    ivory,
    silver,
]
objects = {}
for k, item in data["assets"].items():
    size = Vector(item["size"]) * unit
    if item["mesh"] >= 0:
        mesh = bpy.data.meshes.new(item["body"])
        mesh.from_pydata([Vector(v) * unit for v in item["v"]], [], item["f"])
        mesh.update()
        obj = add(item["body"], mesh, (0, 0, 0))
        mat = materials[item["mesh"]]
    else:
        if k == "55":
            bpy.ops.mesh.primitive_cube_add(size=2)
            obj = bpy.context.object
            for v in obj.data.vertices:
                v.co.x *= size.x
                v.co.y *= size.y
                v.co.z *= size.z
        else:
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=160, radius=size.x, depth=2 * size.y
            )
            obj = bpy.context.object
        mat = {"52": pen, "53": warm, "54": cap, "55": silver}[k]
    obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    obj.data.set_sharp_from_angle(angle=math.radians(43))
    bevel = obj.modifiers.new("Specular edge", "BEVEL")
    bevel.width = 0.005 if int(k) >= 52 else 0.00175
    bevel.segments = 3
    bevel.angle_limit = math.radians(42)
    bevel.harden_normals = True
    norm = obj.modifiers.new("Panel highlights", "WEIGHTED_NORMAL")
    norm.keep_sharp = True
    objects[k] = obj

theta, el = (math.radians(float(x)) for x in (yaw, pitch))
eye = Vector(
    (math.cos(theta) * math.cos(el), math.sin(theta) * math.cos(el), math.sin(el))
)
right = Vector((-math.sin(theta), math.cos(theta), 0))
up = right.cross(-eye)
cam = add("Lens", bpy.data.cameras.new("Camera"), eye * 11)
cam.data.type = "ORTHO"
cam.data.ortho_scale = 3.75
look(cam, (0, 0, 0))
sc.camera = cam


def softbox(name, x, y, z, lum, color, w, h):
    light = bpy.data.lights.new(name, "AREA")
    light.shape = "RECTANGLE"
    light.size = w
    light.size_y = h
    light.energy = lum
    light.color = color
    obj = add(name, light, right * x + up * y + eye * z)
    look(obj, (0, 0, 0))


softbox("silk", -3, 3.9, 2.8, 410, (1, 0.95, 0.89), 2.3, 3.8)
softbox("blue", 0.8, 3, -4, 820, (0.57, 0.75, 1), 3, 0.48)
softbox("orange", 2.9, -0.45, -1.4, 215, (1, 0.37, 0.11), 0.42, 2.7)
softbox("strip", -2.4, 0.5, -1.9, 220, (1, 0.67, 0.31), 0.29, 3.6)
softbox("return", 1.4, 0.8, 4, 95, (0.72, 0.83, 1), 0.75, 2.7)
softbox("floor", 0.7, -3.5, 1, 56, (1, 0.65, 0.48), 4.8, 1.8)
for step in steps:
    ghost = step.startswith("p")
    f = data["frames"][int(step.lstrip("p"))]
    for k, obj in objects.items():
        pos, R = f["transforms"][k]
        obj.location = (Vector(pos) - focus) * unit
        obj.rotation_euler = Matrix(R).to_euler()
        obj.hide_render = ghost and int(k) < 52
    sc.render.filepath = str(Path(name + "-" + step + ".png").resolve())
    bpy.ops.render.render(write_still=True)
