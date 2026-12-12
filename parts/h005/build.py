"""Procedural Blender 5.3 builder for Skyline Rooftop Mini-Golf hole h005 (Cedar Pergola Alley).

Original course by ~census-lark under CC-BY-4.0.
Source https://github.com/loopfunder/skyline-golf/pull/17
Restored geometry, ornament and materials by ~loopfunder-team.
Rebuild from a checkout with Blender 5.3
  blender -b --factory-startup --disable-autoexec --offline-mode -t 2 -P parts/h005/build.py

Use -- --original --out original.gltf to inspect the first edition.
Run headless:
  blender --background --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 \
    --python parts/h005/build.py -- --out parts/h005/hole.gltf
"""
import base64
import json
import math
import struct
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "blender"))
import course_studio as s
from math import atan2, cos, pi, sin, sqrt, tau


def parse_out_path() -> Path:
    argv = sys.argv
    if "--" in argv:
        rest = argv[argv.index("--") + 1 :]
        if "--out" in rest:
            idx = rest.index("--out")
            if idx + 1 < len(rest):
                return Path(rest[idx + 1]).resolve()
    return Path(__file__).resolve().parent / "hole.gltf"


def gltf_to_blender(gx: float, gy: float, gz: float) -> Vector:
    return Vector((gx, -gz, gy))


def hash2(ix: int, iy: int, seed: int) -> float:
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0x7FFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0x7FFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def value_noise(u: float, v: float, period: int, seed: int) -> float:
    x = u * period
    y = v * period
    x0 = int(math.floor(x)) % period
    y0 = int(math.floor(y)) % period
    x1 = (x0 + 1) % period
    y1 = (y0 + 1) % period
    fx = x - math.floor(x)
    fy = y - math.floor(y)
    sx = fx * fx * (3.0 - 2.0 * fx)
    sy = fy * fy * (3.0 - 2.0 * fy)
    n00 = hash2(x0, y0, seed)
    n10 = hash2(x1, y0, seed)
    n01 = hash2(x0, y1, seed)
    n11 = hash2(x1, y1, seed)
    return (n00 + (n10 - n00) * sx) + ((n01 + (n11 - n01) * sx) - (n00 + (n10 - n00) * sx)) * sy


def fbm(u: float, v: float, base_period: int, octaves: int, seed: int) -> float:
    val = 0.0
    amp = 0.5
    norm = 0.0
    p = base_period
    for o in range(octaves):
        val += amp * value_noise(u, v, p, seed + o * 97)
        norm += amp
        amp *= 0.5
        p *= 2
    return val / max(norm, 1e-6)


def make_image(name: str, size: int, pixel_fn, non_color: bool = False):
    img = bpy.data.images.new(name=name, width=size, height=size, alpha=False)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    buf = [0.0] * (size * size * 4)
    inv = 1.0 / size
    idx = 0
    for y in range(size):
        v = y * inv
        for x in range(size):
            r, g, b = pixel_fn(x * inv, v)
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = 1.0
            idx += 4
    img.pixels.foreach_set(buf)
    img.pack()
    return img


def make_textures() -> dict:
    sz = 128
    return {
        "copper_alb": make_image(
            "copper_albedo", sz,
            lambda u, v: (lambda n: (0.84 + 0.14 * n, 0.86 + 0.12 * n, 0.84 + 0.14 * n))(fbm(u, v, 6, 3, 71)),
        ),
        "stone_norm": make_image(
            "stone_normal", sz,
            lambda u, v: (
                0.5 + 0.14 * (fbm(u + 0.01, v, 8, 3, 37) - fbm(u - 0.01, v, 8, 3, 37)),
                0.5 + 0.14 * (fbm(u, v + 0.01, 8, 3, 37) - fbm(u, v - 0.01, 8, 3, 37)),
                0.98,
            ),
            non_color=True,
        ),
        "stone_alb": make_image(
            "stone_albedo", sz,
            lambda u, v: (lambda n: (0.82 + 0.16 * n, 0.81 + 0.15 * n, 0.79 + 0.15 * n))(fbm(u, v, 8, 4, 11)),
        ),
        "stone_rough": make_image(
            "stone_rough", sz,
            lambda u, v: (lambda r: (r, r, r))(0.68 + 0.24 * fbm(u, v, 8, 3, 23)),
            non_color=True,
        ),
        "cedar_norm": make_image(
            "cedar_normal", sz,
            lambda u, v: (
                0.5 + 0.08 * (fbm(u + 0.01, v, 8, 2, 61) - fbm(u - 0.01, v, 8, 2, 61)),
                0.5 + 0.16 * math.cos(v * math.pi * 16.0 + 3.2 * fbm(u, v, 4, 3, 53)),
                0.98,
            ),
            non_color=True,
        ),
        "cedar_alb": make_image(
            "cedar_albedo", sz,
            lambda u, v: (lambda g: (0.76 + 0.22 * g, 0.72 + 0.20 * g, 0.68 + 0.18 * g))(
                0.5 + 0.5 * math.sin(v * math.pi * 16.0 + 3.2 * fbm(u, v, 4, 3, 53))
            ),
        ),
        "turf_alb": make_image(
            "turf_albedo", sz,
            lambda u, v: (
                lambda s, n: (0.78 + 0.14 * s + 0.08 * n, 0.82 + 0.14 * s + 0.06 * n, 0.76 + 0.12 * s + 0.06 * n)
            )(0.5 + 0.5 * math.sin(v * math.pi * 6.0), fbm(u, v, 16, 3, 89)),
        ),
    }


def make_pbr_material(
    name: str, base_color, metallic: float = 0.0, roughness: float = 0.65,
    emission_color=None, emission_strength: float = 0.0,
    base_tex=None, rough_tex=None, normal_tex=None, normal_strength: float = 0.35,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    rgba = (*base_color[:3], base_color[3] if len(base_color) > 3 else 1.0)
    if base_tex is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = base_tex
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[6].default_value = rgba
        nt.links.new(tex.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Metallic"].default_value = float(metallic)
    if rough_tex is not None:
        rtex = nt.nodes.new("ShaderNodeTexImage")
        rtex.image = rough_tex
        nt.links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = float(roughness)
    if normal_tex is not None:
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = normal_tex
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = float(normal_strength)
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    if emission_color is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emission_color[:3], 1.0)
        bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
    return mat


def make_materials(tex: dict) -> dict:
    return {
        "brass": make_pbr_material("AgedBrushedBrass", (0.48, 0.32, 0.095), 0.92, 0.24, base_tex=tex["copper_alb"]),
        "granite": make_pbr_material(
            "WeatheredGranite", (0.11, 0.115, 0.125), 0.0, 0.84,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "copper": make_pbr_material("PatinatedCopper", (0.25, 0.12, 0.055), 0.88, 0.30, base_tex=tex["copper_alb"]),
        "verdigris": make_pbr_material("VerdigrisCopper", (0.052, 0.145, 0.105), 0.72, 0.40, base_tex=tex["copper_alb"]),
        "iron": make_pbr_material("DarkWroughtIron", (0.032, 0.035, 0.042), 0.86, 0.36),
        "cedar": make_pbr_material(
            "AgedCedarTimber", (0.165, 0.062, 0.022), 0.0, 0.72,
            base_tex=tex["cedar_alb"], normal_tex=tex["cedar_norm"]
        ),
        "cup_well": make_pbr_material("RecessedCupWell", (0.008, 0.008, 0.010), 0.0, 0.95),
        "limestone": make_pbr_material(
            "DressedLimestone", (0.27, 0.24, 0.19), 0.0, 0.78,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "concrete": make_pbr_material(
            "RooftopConcrete", (0.09, 0.095, 0.105), 0.0, 0.90,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"]
        ),
        "turf": make_pbr_material("EmeraldPuttingTurf", (0.018, 0.092, 0.028), 0.0, 0.90, base_tex=tex["turf_alb"]),
        "pennant": make_pbr_material("PennantCrimson", (0.38, 0.03, 0.022), 0.0, 0.62),
        "dark_cedar": make_pbr_material(
            "OiledDarkCedar", (0.088, 0.034, 0.014), 0.0, 0.68,
            base_tex=tex["cedar_alb"], normal_tex=tex["cedar_norm"]
        ),
        "tungsten": make_pbr_material(
            "WarmTungstenGlass", (0.98, 0.68, 0.26), 0.0, 0.18,
            emission_color=(1.0, 0.65, 0.22), emission_strength=3.6
        ),
        "terracotta": make_pbr_material(
            "KilnTerracotta", (0.22, 0.062, 0.030), 0.0, 0.80,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "boxwood_deep": make_pbr_material("BoxwoodDeep", (0.015, 0.065, 0.018), 0.0, 0.88, base_tex=tex["turf_alb"]),
        "boxwood_olive": make_pbr_material("BoxwoodOlive", (0.028, 0.088, 0.022), 0.0, 0.86, base_tex=tex["turf_alb"]),
        "tee_mat": make_pbr_material("WovenTeeMat", (0.012, 0.042, 0.022), 0.0, 0.94, base_tex=tex["turf_alb"]),
    }


def apply_box_uv(bm: bmesh.types.BMesh, scale: float = 0.5):
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (co.x * scale, co.y * scale)
            elif ax >= ay and ax >= az:
                loop[uv_layer].uv = (co.y * scale, co.z * scale)
            else:
                loop[uv_layer].uv = (co.x * scale, co.z * scale)


def finalize_bmesh(name: str, bm: bmesh.types.BMesh, mat, location=(0.0, 0.0, 0.0), rot_euler=(0.0, 0.0, 0.0)):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    apply_box_uv(bm)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rot_euler
    obj.data.materials.append(mat)
    return obj


def add_box(name: str, center_gltf, size_gltf, mat, rot_y: float = 0.0, rot_z: float = 0.0, bevel: float = 0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size_gltf
    bmesh.ops.scale(bm, vec=(sx, sz, sy), verts=bm.verts)
    if "--original" not in sys.argv and name.startswith(('ppost_', 'pshoe_', 'pbrace_', 'rafter_', 'baf_strap_', 'curb_', 'pbase_')):
        bevel = 0.0
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES", clamp_overlap=True)
    return finalize_bmesh(name, bm, mat, location=gltf_to_blender(*center_gltf), rot_euler=(0.0, -rot_z, -rot_y))


def add_cone(name: str, base_gltf, r1: float, r2: float, height: float, segments: int, mat, rot_y: float = 0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=r1, radius2=r2, depth=height)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, height * 0.5), verts=bm.verts)
    return finalize_bmesh(name, bm, mat, location=gltf_to_blender(*base_gltf), rot_euler=(0.0, 0.0, -rot_y))


def add_wall(name: str, x1: float, z1: float, x2: float, z2: float, height: float, mat_body, mat_cap, mat_plinth, width: float = 0.22):
    mx = (x1 + x2) * 0.5
    mz = (z1 + z2) * 0.5
    dx = x2 - x1
    dz = z2 - z1
    length = math.hypot(dx, dz) + width * 0.55
    angle = math.atan2(dz, dx)
    add_box(f"{name}_plinth", (mx, 0.015, mz), (length + 0.03, 0.09, width + 0.04), mat_plinth, rot_y=angle, bevel=0.01)
    add_box(f"{name}_body", (mx, height * 0.5 - 0.04, mz), (length, height, width), mat_body, rot_y=angle, bevel=0.016)
    add_box(f"{name}_cap", (mx, height - 0.006, mz), (length + 0.044, 0.068, width + 0.044), mat_cap, rot_y=angle, bevel=0.01)


def add_planter(prefix: str, x: float, z: float, mats: dict):
    add_box(f"{prefix}_foot", (x, 0.0, z), (0.76, 0.12, 0.76), mats["limestone"], bevel=0.016)
    add_box(f"{prefix}_body", (x, 0.26, z), (0.68, 0.56, 0.68), mats["terracotta"], bevel=0.02)
    add_box(f"{prefix}_lip", (x, 0.55, z), (0.76, 0.07, 0.76), mats["limestone"], bevel=0.014)
    add_box(f"{prefix}_soil", (x, 0.51, z), (0.56, 0.08, 0.56), mats["dark_cedar"])
    add_cone(f"{prefix}_sh1", (x, 0.52, z), 0.24, 0.14, 0.36, 10, mats["boxwood_deep"])
    add_cone(f"{prefix}_sh2", (x + 0.13, 0.56, z - 0.10), 0.17, 0.08, 0.32, 10, mats["boxwood_olive"])
    add_cone(f"{prefix}_sh3", (x - 0.12, 0.54, z + 0.11), 0.16, 0.08, 0.28, 10, mats["boxwood_deep"])
    add_cone(f"{prefix}_sh4", (x, 0.80, z), 0.15, 0.04, 0.24, 10, mats["boxwood_olive"])


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "--original" in sys.argv:
        mats = make_materials(make_textures())
    else:
        tokens = {
            "brass": "AgedBrushedBrass",
            "granite": "WeatheredGranite",
            "copper": "PatinatedCopper",
            "verdigris": "VerdigrisCopper",
            "iron": "DarkWroughtIron",
            "cedar": "AgedCedarTimber",
            "cup_well": "RecessedCupWell",
            "limestone": "DressedLimestone",
            "concrete": "RooftopConcrete",
            "turf": "EmeraldPuttingTurf",
            "pennant": "PennantCrimson",
            "dark_cedar": "OiledDarkCedar",
            "tungsten": "WarmTungstenGlass",
            "terracotta": "KilnTerracotta",
            "boxwood_deep": "BoxwoodDeep",
            "boxwood_olive": "BoxwoodOlive",
            "tee_mat": "WovenTeeMat",
        }
        mats = {key: bpy.data.materials.new(token) for key, token in tokens.items()}

    # 1. Deck slab, coping & fairway turf
    add_box("deck_slab", (0.0, -0.40, 0.0), (6.60, 0.62, 21.60), mats["concrete"], bevel=0.04)
    add_box("deck_coping", (0.0, -0.068, 0.0), (5.80, 0.084, 20.80), mats["limestone"], bevel=0.02)
    add_box("fairway_turf", (0.0, -0.02, 0.0), (4.88, 0.04, 20.08), mats["turf"])

    # 2. Perimeter curbs and back corner chamfers
    curb_segs = [
        (-2.4, -10.0, 2.4, -10.0),
        (2.4, -10.0, 2.4, 10.0),
        (2.4, 10.0, -2.4, 10.0),
        (-2.4, 10.0, -2.4, -10.0),
        (-2.4, -8.3, -1.1, -10.0),
        (2.4, -8.3, 1.1, -10.0),
    ]
    for i, (x1, z1, x2, z2) in enumerate(curb_segs):
        add_wall(f"curb_{i}", x1, z1, x2, z2, 0.36, mats["limestone"], mats["cedar"], mats["granite"])

    # 3. Staggered cedar baffles with brass caps and iron strap brackets
    baffles = [
        (-2.4, 2.8, 0.55, 2.2),
        (2.4, -2.4, -0.55, -3.0),
    ]
    for bi, (x1, z1, x2, z2) in enumerate(baffles):
        add_wall(f"baffle_{bi}", x1, z1, x2, z2, 0.56, mats["cedar"], mats["brass"], mats["granite"], width=0.28)
        angle = math.atan2(z2 - z1, x2 - x1)
        for t in (0.28, 0.72):
            sx = x1 + (x2 - x1) * t
            sz = z1 + (z2 - z1) * t
            add_box(f"baf_strap_{bi}_{t:.2f}", (sx, 0.26, sz), (0.10, 0.54, 0.32), mats["iron"], rot_y=angle, bevel=0.008)

    # 4. Full-length cedar pergola colonnade (6 post pairs)
    post_zs = [-8.40, -5.04, -1.68, 1.68, 5.04, 8.40]
    for pi, pz in enumerate(post_zs):
        for side, sx, brace_x, brace_rz in (("e", 2.74, 2.44, -math.pi / 4.0), ("w", -2.74, -2.44, math.pi / 4.0)):
            add_box(f"pbase_{pi}_{side}", (sx, 0.22, pz), (0.44, 0.56, 0.44), mats["limestone"], bevel=0.02)
            add_box(f"pshoe_{pi}_{side}", (sx, 0.54, pz), (0.30, 0.14, 0.30), mats["iron"], bevel=0.01)
            add_box(f"ppost_{pi}_{side}", (sx, 1.785, pz), (0.22, 2.57, 0.22), mats["cedar"], bevel=0.015)
            add_box(f"pbrace_in_{pi}_{side}", (brace_x, 2.75, pz), (0.76, 0.11, 0.11), mats["dark_cedar"], rot_z=brace_rz, bevel=0.01)

    for side, sx in (("e", 2.74), ("w", -2.74)):
        add_box(f"girder_{side}", (sx, 3.13, 0.0), (0.24, 0.26, 18.20), mats["dark_cedar"], bevel=0.015)
        add_box(f"girder_cap_{side}", (sx, 3.28, 0.0), (0.28, 0.04, 18.26), mats["verdigris"])

    for ri in range(11):
        rz = -9.0 + ri * 1.80
        add_box(f"rafter_{ri}", (0.0, 3.37, rz), (6.40, 0.20, 0.14), mats["cedar"], bevel=0.012)

    for li, lx in enumerate([-2.15, -1.55, -0.95, -0.35, 0.35, 0.95, 1.55, 2.15]):
        add_box(f"louver_{li}", (lx, 3.51, 0.0), (0.094, 0.094, 18.60), mats["cedar"])

    # 5. Four alternating hanging pendant lanterns aligned with rafters
    for pi, (px, pz) in enumerate([(-2.05, 5.4), (2.05, 1.8), (-2.05, -1.8), (2.05, -5.4)]):
        add_cone(f"pend_rod_{pi}", (px, 2.49, pz), 0.016, 0.016, 0.80, 8, mats["iron"])
        add_cone(f"pend_cap_{pi}", (px, 2.41, pz), 0.195, 0.04, 0.14, 10, mats["verdigris"])
        add_box(f"pend_glow_{pi}", (px, 2.31, pz), (0.16, 0.22, 0.16), mats["tungsten"])
        add_box(f"pend_bot_{pi}", (px, 2.19, pz), (0.20, 0.04, 0.20), mats["brass"])

    # 6. Approach bollard bumper at (-1.1, -5.7)
    bx, bz = -1.1, -5.7
    add_cone("approach_bollard_base", (bx, -0.04, bz), 0.345, 0.335, 0.16, 18, mats["granite"])
    add_cone("approach_bollard_body", (bx, 0.10, bz), 0.318, 0.318, 0.58, 18, mats["copper"])
    add_cone("approach_bollard_band1", (bx, 0.15, bz), 0.338, 0.338, 0.075, 18, mats["brass"])
    add_cone("approach_bollard_band2", (bx, 0.60, bz), 0.331, 0.331, 0.070, 18, mats["brass"])
    add_cone("approach_bollard_cap", (bx, 0.66, bz), 0.311, 0.125, 0.16, 18, mats["verdigris"])
    add_cone("approach_bollard_knob", (bx, 0.80, bz), 0.116, 0.050, 0.10, 12, mats["brass"])

    # 7. Tee, cup, flagstick & south bench
    tx, tz = 0.0, 8.2
    add_box("tee_frame", (tx, -0.005, tz), (1.28, 0.018, 0.74), mats["dark_cedar"], bevel=0.004)
    add_box("tee_mat", (tx, -0.002, tz), (1.18, 0.024, 0.64), mats["tee_mat"], bevel=0.004)
    for side, mx in (("l", tx - 0.48), ("r", tx + 0.48)):
        add_cone(f"tee_mk_{side}", (mx, -0.01, tz), 0.055, 0.042, 0.072, 12, mats["brass"])
        add_cone(f"tee_mk_cap_{side}", (mx, 0.056, tz), 0.045, 0.012, 0.022, 12, mats["copper"])

    cx, cz = 0.0, -8.2
    add_cone("cup_rim", (cx, -0.022, cz), 0.285, 0.285, 0.030, 20, mats["brass"])
    add_cone("cup_well", (cx, -0.020, cz), 0.232, 0.232, 0.033, 20, mats["cup_well"])

    fx, fz = 0.0, -8.54
    add_cone("flag_base", (fx, -0.02, fz), 0.072, 0.052, 0.085, 12, mats["iron"])
    add_cone("flag_collar", (fx, 0.055, fz), 0.046, 0.046, 0.045, 12, mats["brass"])
    add_cone("flag_pole", (fx, 0.04, fz), 0.020, 0.018, 1.92, 10, mats["brass"])
    add_cone("flag_finial", (fx, 1.93, fz), 0.042, 0.008, 0.075, 10, mats["copper"])
    add_box("flag_trim", (fx + 0.02, 1.72, fz), (0.05, 0.31, 0.028), mats["brass"])
    add_box("flag_pennant", (fx + 0.27, 1.72, fz), (0.54, 0.30, 0.022), mats["pennant"], bevel=0.004)

    add_box("bench_leg_-0.85", (-0.85, 0.20, 10.42), (0.10, 0.48, 0.42), mats["iron"])
    add_box("bench_leg_0.85", (0.85, 0.20, 10.42), (0.10, 0.48, 0.42), mats["iron"])
    add_box("bench_seat", (0.0, 0.44, 10.42), (2.20, 0.08, 0.46), mats["cedar"], bevel=0.015)

    # 8. Six flanking terracotta boxwood planters
    for idx, (px, pz) in enumerate([(-2.85, -6.7), (2.85, -6.7), (-2.85, 0.0), (2.85, 0.0), (-2.85, 6.7), (2.85, 6.7)]):
        add_planter(f"planter_{idx}", px, pz, mats)


def export_hole_gltf(out_path: Path):
    for obj in list(bpy.data.objects):
        if obj.type not in {"MESH", "CURVE", "SURFACE", "META", "EMPTY"}:
            bpy.data.objects.remove(obj, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_glb = Path(tmp) / "hole.glb"
        bpy.ops.export_scene.gltf(
            filepath=str(tmp_glb),
            export_format="GLB",
            export_image_format="JPEG",
            export_jpeg_quality=85,
            export_yup=True,
            export_apply=True,
            export_texcoords=True,
            export_normals=True,
            export_materials="EXPORT",
            export_cameras=False,
            export_lights=False,
            export_animations=False,
            export_skins=False,
            export_morph=False,
        )
        glb = tmp_glb.read_bytes()

    magic, ver, total = struct.unpack_from("<III", glb, 0)
    if magic != 0x46546C67 or ver != 2 or total != len(glb):
        raise ValueError("Invalid GLB output from Blender")
    json_len, json_type = struct.unpack_from("<II", glb, 12)
    if json_type != 0x4E4F534A:
        raise ValueError("Missing GLB JSON chunk")
    doc = json.loads(glb[20 : 20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_data = b""
    if bin_off + 8 <= len(glb):
        bin_len, bin_type = struct.unpack_from("<II", glb, bin_off)
        if bin_type != 0x004E4942:
            raise ValueError("Malformed GLB BIN chunk")
        bin_data = glb[bin_off + 8 : bin_off + 8 + bin_len]

    for key in ("cameras", "lights", "skins", "animations"):
        doc.pop(key, None)
    if doc.get("textures"):
        old_texs = doc["textures"]
        new_texs = []
        remap = {}
        seen = {}
        for idx, tex in enumerate(old_texs):
            k = (tex.get("sampler"), tex.get("source"))
            if k not in seen:
                seen[k] = len(new_texs)
                new_texs.append(tex)
            remap[idx] = seen[k]
        doc["textures"] = new_texs
        for mat in doc.get("materials", []):
            pbr = mat.get("pbrMetallicRoughness") or {}
            for info in (
                pbr.get("baseColorTexture"),
                pbr.get("metallicRoughnessTexture"),
                mat.get("normalTexture"),
                mat.get("occlusionTexture"),
                mat.get("emissiveTexture"),
            ):
                if isinstance(info, dict) and "index" in info:
                    info["index"] = remap[info["index"]]
    if doc.get("buffers"):
        exact_len = int(doc["buffers"][0]["byteLength"])
        b64 = base64.b64encode(bin_data[:exact_len]).decode("ascii")
        doc["buffers"][0] = {
            "byteLength": exact_len,
            "uri": f"data:application/octet-stream;base64,{b64}",
        }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=True) + "\n", encoding="utf-8")


def edit(obj):
    """Open a slot in the central trellis so the ball and baffles read."""
    if obj.name.startswith("louver_") and abs(obj.location.x) < 1.70:
        return False
    if obj.name.startswith("rafter_") and int(obj.name.split('_')[1])%2:
        return False


def details(hole):
    """Wisteria racemes catch the light along the outer cedar trellis."""
    for side in (-1, 1):
        x = 2.74*side
        for i,z in enumerate((-8.40,-5.04,-1.68,1.68,5.04,8.40)):
            s.box('Gold', x,z,2.34,2.41,.252,.254)
            s.box('Patina', x,z,.616,.688,.242,.246)
        for z in (-7.2,-3.6,0,3.6,7.2):
            s.box('Cedar',side*2.545,z,3.276,3.47,1.31,.136)
        # Small trailing stems alternate in length and hue. Keep the white
        # flowers at the entrance ends and violet clusters along the sides.
        for j,z in enumerate((-8.76,-5.36,-1.83,1.78,5.42,8.90)):
            s.vines(2.15*side,z,3.52,.135,.82+.219*sin(j*2.6+side),.69*j+side,
                    'Ivory' if j in (0,5) else 'Amethyst',4,1.61)
            s.box('Gold',3.038*side,(-9,-5.4,-1.8,1.8,5.4,9)[j],3.267,3.487,.051,.167)
        # Wooden trellis endgrain caps are centred on the actual cross bars.
        for z in (-9,-7.2,-5.4,-3.6,-1.8,0,1.8,3.6,5.4,7.2,9):
            s.box('Walnut',3.193*side,z,3.274,3.464,.039,.133)

        # The upper leaf masses lean alternately in and out of the woodwork.
        for j in range(22):
            z=-8.97+j*.855
            u=side*2.15
            x=u+side*(.46 if j%2 else -.32)
            p=[(u,z,3.526),(x,z+.11,3.596),(x+.19*side,z+.45,3.51),
               (u,z+.808,3.549),(u-.16*side,z+.28,3.578),
               ((x+u)*.5,z+.385,3.752)]
            s.store('Lime' if j%3 else 'Fern',p,[(i,(i+1)%5,5) for i in range(5)])


def main():
    build()
    if "--original" in sys.argv:
        export_hole_gltf(parse_out_path())
        return
    s.finish(HERE, parse_out_path(), "~census-lark", 17, details, edit=edit)


if __name__ == "__main__":
    main()
