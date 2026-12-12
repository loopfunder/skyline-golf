"""Procedural Blender 5.3 builder for Skyline Rooftop Mini-Golf hole h006 (Copper Lantern Bend).

Original course by ~census-lark under CC-BY-4.0.
Source https://github.com/loopfunder/skyline-golf/pull/18
Restored geometry, ornament and materials by ~loopfunder-team.
Rebuild from a checkout with Blender 5.3
  blender -b --factory-startup --disable-autoexec --offline-mode -t 2 -P parts/h006/build.py

Use -- --original --out original.gltf to inspect the first edition.
Run headless:
  blender --background --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 \
    --python parts/h006/build.py -- --out parts/h006/hole.gltf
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
        "copper_alb": make_image(
            "copper_albedo", sz,
            lambda u, v: (lambda n: (0.84 + 0.14 * n, 0.86 + 0.12 * n, 0.84 + 0.14 * n))(fbm(u, v, 6, 3, 71)),
        ),
        "turf_alb": make_image(
            "turf_albedo", sz,
            lambda u, v: (
                lambda s, n: (0.78 + 0.14 * s + 0.08 * n, 0.82 + 0.14 * s + 0.06 * n, 0.76 + 0.12 * s + 0.06 * n)
            )(0.5 + 0.5 * math.sin(v * math.pi * 6.0), fbm(u, v, 16, 3, 89)),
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
        "granite": make_pbr_material(
            "WeatheredGranite", (0.11, 0.115, 0.125), 0.0, 0.84,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "copper": make_pbr_material("PatinatedCopper", (0.25, 0.12, 0.055), 0.88, 0.30, base_tex=tex["copper_alb"]),
        "brass": make_pbr_material("AgedBrushedBrass", (0.48, 0.32, 0.095), 0.92, 0.24, base_tex=tex["copper_alb"]),
        "tungsten": make_pbr_material(
            "WarmTungstenGlass", (0.98, 0.68, 0.26), 0.0, 0.18,
            emission_color=(1.0, 0.65, 0.22), emission_strength=3.6
        ),
        "iron": make_pbr_material("DarkWroughtIron", (0.032, 0.035, 0.042), 0.86, 0.36),
        "limestone": make_pbr_material(
            "DressedLimestone", (0.27, 0.24, 0.19), 0.0, 0.78,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "verdigris": make_pbr_material("VerdigrisCopper", (0.052, 0.145, 0.105), 0.72, 0.40, base_tex=tex["copper_alb"]),
        "cup_well": make_pbr_material("RecessedCupWell", (0.008, 0.008, 0.010), 0.0, 0.95),
        "concrete": make_pbr_material(
            "RooftopConcrete", (0.09, 0.095, 0.105), 0.0, 0.90,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"]
        ),
        "turf": make_pbr_material("EmeraldPuttingTurf", (0.018, 0.092, 0.028), 0.0, 0.90, base_tex=tex["turf_alb"]),
        "pennant": make_pbr_material("PennantCrimson", (0.38, 0.03, 0.022), 0.0, 0.62),
        "cedar": make_pbr_material(
            "AgedCedarTimber", (0.165, 0.062, 0.022), 0.0, 0.72,
            base_tex=tex["cedar_alb"], normal_tex=tex["cedar_norm"]
        ),
        "terracotta": make_pbr_material(
            "KilnTerracotta", (0.22, 0.062, 0.030), 0.0, 0.80,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "boxwood_deep": make_pbr_material("BoxwoodDeep", (0.015, 0.065, 0.018), 0.0, 0.88, base_tex=tex["turf_alb"]),
        "boxwood_olive": make_pbr_material("BoxwoodOlive", (0.028, 0.088, 0.022), 0.0, 0.86, base_tex=tex["turf_alb"]),
        "dark_cedar": make_pbr_material(
            "OiledDarkCedar", (0.088, 0.034, 0.014), 0.0, 0.68,
            base_tex=tex["cedar_alb"], normal_tex=tex["cedar_norm"]
        ),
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


def add_box(name: str, center_gltf, size_gltf, mat, rot_x: float = 0.0, rot_y: float = 0.0, bevel: float = 0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size_gltf
    bmesh.ops.scale(bm, vec=(sx, sz, sy), verts=bm.verts)
    if "--original" not in sys.argv and name.startswith(('lwall_', 'rail_', 'lt_')):
        bevel = 0.0
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=(2 if "--original" in sys.argv else 1), affect="EDGES", clamp_overlap=True)
    return finalize_bmesh(name, bm, mat, location=gltf_to_blender(*center_gltf), rot_euler=(-rot_x, 0.0, -rot_y))


def add_cone(name: str, base_gltf, r1: float, r2: float, height: float, segments: int, mat, rot_y: float = 0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=r1, radius2=r2, depth=height)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, height * 0.5), verts=bm.verts)
    return finalize_bmesh(name, bm, mat, location=gltf_to_blender(*base_gltf), rot_euler=(0.0, 0.0, -rot_y))


def add_prism_xz(name: str, pts_xz, y0: float, y1: float, mat):
    bm = bmesh.new()
    bot = [bm.verts.new((x, -z, y0)) for (x, z) in pts_xz]
    top = [bm.verts.new((x, -z, y1)) for (x, z) in pts_xz]
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    n = len(pts_xz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([bot[i], bot[j], top[j], top[i]])
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return finalize_bmesh(name, bm, mat)


def offset_poly_xz(pts_xz, offset: float):
    # Counter-clockwise polygon in (x, z) -> outward normal of edge (p0->p1) is (-dz, dx)
    n = len(pts_xz)
    lines = []
    for i in range(n):
        x0, z0 = pts_xz[i]
        x1, z1 = pts_xz[(i + 1) % n]
        dx, dz = x1 - x0, z1 - z0
        ln = math.hypot(dx, dz)
        nx, nz = -dz / ln, dx / ln
        lines.append((x0 + nx * offset, z0 + nz * offset, dx, dz))
    out = []
    for i in range(n):
        ax, az, adx, adz = lines[(i - 1) % n]
        bx, bz, bdx, bdz = lines[i]
        det = adx * bdz - adz * bdx
        if abs(det) < 1e-8:
            out.append((bx, bz))
        else:
            t = ((bx - ax) * bdz - (bz - az) * bdx) / det
            out.append((ax + t * adx, az + t * adz))
    return out


def add_wall(name: str, x1: float, z1: float, x2: float, z2: float, height: float, mat_body, mat_cap, mat_plinth, width: float = 0.24):
    mx = (x1 + x2) * 0.5
    mz = (z1 + z2) * 0.5
    dx = x2 - x1
    dz = z2 - z1
    length = math.hypot(dx, dz) + width * 0.55
    angle = math.atan2(dz, dx)
    add_box(f"{name}_plinth", (mx, 0.015, mz), (length + 0.03, 0.09, width + 0.04), mat_plinth, rot_y=angle, bevel=0.01)
    add_box(f"{name}_body", (mx, height * 0.5 - 0.04, mz), (length, height, width), mat_body, rot_y=angle, bevel=0.016)
    add_box(f"{name}_cap", (mx, height - 0.006, mz), (length + 0.044, 0.068, width + 0.044), mat_cap, rot_y=angle, bevel=0.01)


def add_lantern(prefix: str, x: float, z: float, col_h: float, mats: dict):
    add_box(f"{prefix}_ped", (x, 0.18, z), (0.44, 0.48, 0.44), mats["limestone"], bevel=0.02)
    add_box(f"{prefix}_pedcap", (x, 0.43, z), (0.50, 0.06, 0.50), mats["granite"], bevel=0.012)
    add_cone(f"{prefix}_col", (x, 0.44, z), 0.071, 0.062, col_h, 12, mats["iron"])
    ry = 0.44 + col_h - 0.14
    add_cone(f"{prefix}_ring", (x, ry, z), 0.09, 0.09, 0.07, 12, mats["brass"])
    ly = 0.44 + col_h + 0.01
    add_box(f"{prefix}_lbase", (x, ly, z), (0.28, 0.07, 0.28), mats["brass"], bevel=0.012)
    gy = ly + 0.18
    add_box(f"{prefix}_glass", (x, gy, z), (0.20, 0.30, 0.20), mats["tungsten"])
    for sx in (-0.115, 0.115):
        for sz in (-0.115, 0.115):
            add_box(f"{prefix}_m_{sx:.2f}_{sz:.2f}", (x + sx, gy, z + sz), (0.028, 0.32, 0.028), mats["iron"])
    add_cone(f"{prefix}_roof", (x, gy + 0.14, z), 0.26, 0.04, 0.22, 4, mats["verdigris"], rot_y=math.pi / 4.0)
    add_cone(f"{prefix}_fin", (x, gy + 0.33, z), 0.045, 0.008, 0.11, 8, mats["brass"])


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
            "granite": "WeatheredGranite",
            "copper": "PatinatedCopper",
            "brass": "AgedBrushedBrass",
            "tungsten": "WarmTungstenGlass",
            "iron": "DarkWroughtIron",
            "limestone": "DressedLimestone",
            "verdigris": "VerdigrisCopper",
            "cup_well": "RecessedCupWell",
            "concrete": "RooftopConcrete",
            "turf": "EmeraldPuttingTurf",
            "pennant": "PennantCrimson",
            "cedar": "AgedCedarTimber",
            "terracotta": "KilnTerracotta",
            "boxwood_deep": "BoxwoodDeep",
            "boxwood_olive": "BoxwoodOlive",
            "dark_cedar": "OiledDarkCedar",
            "tee_mat": "WovenTeeMat",
        }
        mats = {key: bpy.data.materials.new(token) for key, token in tokens.items()}

    # 1. L-shaped deck, coping, and fairway turf (CCW in glTF XZ)
    l_poly = [
        (-5.4, 7.6), (-0.6, 7.6), (-0.6, -0.6), (0.6, -1.8),
        (5.8, -1.8), (5.8, -6.8), (-2.6, -6.8), (-5.4, -4.0),
    ]
    add_prism_xz("deck_slab_L", offset_poly_xz(l_poly, 0.75), -0.72, -0.10, mats["concrete"])
    add_prism_xz("deck_coping_L", offset_poly_xz(l_poly, 0.38), -0.11, -0.036, mats["limestone"])
    add_prism_xz("fairway_turf_L", offset_poly_xz(l_poly, 0.04), -0.04, 0.0, mats["turf"])

    # 2. Perimeter & chamfer walls
    wall_defs = [
        (-5.4, 7.6, -0.6, 7.6, 0.38, mats["cedar"]),
        (-0.6, 7.6, -0.6, -0.6, 0.38, mats["cedar"]),
        (-0.6, -0.6, 0.6, -1.8, 0.38, mats["copper"]),
        (0.6, -1.8, 5.8, -1.8, 0.38, mats["cedar"]),
        (5.8, -1.8, 5.8, -6.8, 0.38, mats["cedar"]),
        (5.8, -6.8, -2.6, -6.8, 0.38, mats["cedar"]),
        (-2.6, -6.8, -5.4, -4.0, 0.48, mats["copper"]),
        (-5.4, -4.0, -5.4, 7.6, 0.38, mats["cedar"]),
        (4.5, -6.8, 5.8, -5.5, 0.38, mats["copper"]),
    ]
    for i, (x1, z1, x2, z2, h, cap_m) in enumerate(wall_defs):
        add_wall(f"lwall_{i}", x1, z1, x2, z2, h, mats["limestone"], cap_m, mats["granite"])

    # 3. Patinated copper arch spanning z=-7.0 to z=-1.6 at x=0.90
    ax = 0.90
    for side, az in (("n", -7.0), ("s", -1.6)):
        add_box(f"arch_base_{side}", (ax, 0.24, az), (0.64, 0.62, 0.64), mats["granite"], bevel=0.02)
        add_box(f"arch_pier_{side}", (ax, 1.48, az), (0.50, 2.04, 0.50), mats["limestone"], bevel=0.02)
        add_box(f"arch_cap_{side}", (ax, 2.54, az), (0.62, 0.14, 0.62), mats["copper"], bevel=0.015)

    cz_arch = -4.30
    half_span = 2.70
    arch_rise = 1.07
    arch_spring = 2.561
    for i in range(11):
        az = -6.755 + i * 0.491
        u = (az - cz_arch) / half_span
        ay = arch_spring + arch_rise * (1.0 - u * u)
        dydz = -2.0 * arch_rise * u / half_span
        ang = math.atan(dydz)
        seg_len = 0.57 + 0.11 * abs(u)
        add_box(f"arch_rib_{i}", (ax, ay, az), (0.34, 0.22, seg_len), mats["verdigris"], rot_x=ang, bevel=0.015)
        add_box(f"arch_trim_{i}", (ax, ay - 0.11, az), (0.24, 0.06, seg_len), mats["brass"], rot_x=ang)

    add_box("arch_tierod", (ax, 2.74, cz_arch), (0.06, 0.06, 5.20), mats["iron"])
    for sz, top_y in ((-5.6, 3.39), (-4.3, 3.64), (-3.0, 3.39)):
        h = top_y - 2.74
        add_box(f"arch_strut_{sz:.1f}", (ax, 2.74 + h * 0.5, sz), (0.054, h, 0.054), mats["iron"])

    add_cone("arch_pend_rod", (ax, 2.32, cz_arch), 0.02, 0.02, 0.44, 10, mats["iron"])
    add_cone("arch_pend_roof", (ax, 2.26, cz_arch), 0.24, 0.04, 0.16, 12, mats["copper"])
    add_box("arch_pend_glow", (ax, 2.14, cz_arch), (0.18, 0.24, 0.18), mats["tungsten"])
    add_box("arch_pend_bot", (ax, 2.01, cz_arch), (0.22, 0.04, 0.22), mats["brass"])

    # 4. Central rebound bollard at (-2.3, -3.7)
    bx, bz = -2.3, -3.7
    add_cone("center_rebound_bollard_base", (bx, -0.04, bz), 0.505, 0.495, 0.16, 20, mats["granite"])
    add_cone("center_rebound_bollard_body", (bx, 0.10, bz), 0.466, 0.466, 0.80, 20, mats["copper"])
    add_cone("center_rebound_bollard_band1", (bx, 0.15, bz), 0.496, 0.496, 0.075, 20, mats["brass"])
    add_cone("center_rebound_bollard_band2", (bx, 0.82, bz), 0.486, 0.486, 0.070, 20, mats["brass"])
    add_cone("center_rebound_bollard_cap", (bx, 0.88, bz), 0.456, 0.180, 0.16, 20, mats["verdigris"])
    add_cone("center_rebound_bollard_knob", (bx, 1.02, bz), 0.170, 0.065, 0.10, 14, mats["brass"])

    # 5. Six corner lanterns
    for name, lx, lz, lh in [
        ("lt_sw", -5.75, 7.80, 1.10),
        ("lt_se", -0.25, 7.80, 1.10),
        ("lt_nw1", -5.75, -4.10, 1.25),
        ("lt_nw2", -2.75, -7.10, 1.25),
        ("lt_ne", 6.10, -7.10, 1.20),
        ("lt_ec", 6.10, -1.50, 1.15),
    ]:
        add_lantern(name, lx, lz, lh, mats)

    # 6. Four terracotta planters
    for idx, (px, pz) in enumerate([(-5.80, 2.20), (-0.12, 3.20), (3.40, -1.42), (3.40, -7.15)]):
        add_planter(f"planter_{idx}", px, pz, mats)

    # 7. Tee, cup & flagstick
    tx, tz = -3.0, 5.8
    add_box("tee_frame", (tx, -0.005, tz), (1.28, 0.018, 0.74), mats["dark_cedar"], bevel=0.004)
    add_box("tee_mat", (tx, -0.002, tz), (1.18, 0.024, 0.64), mats["tee_mat"], bevel=0.004)
    for side, mx in (("l", tx - 0.48), ("r", tx + 0.48)):
        add_cone(f"tee_mk_{side}", (mx, -0.01, tz), 0.055, 0.042, 0.072, 12, mats["brass"])
        add_cone(f"tee_mk_cap_{side}", (mx, 0.056, tz), 0.045, 0.012, 0.022, 12, mats["copper"])

    cx, cz = 4.0, -4.3
    add_cone("cup_rim", (cx, -0.022, cz), 0.285, 0.285, 0.030, 20, mats["brass"])
    add_cone("cup_well", (cx, -0.020, cz), 0.232, 0.232, 0.033, 20, mats["cup_well"])

    fx, fz = 4.34, -4.30
    add_cone("flag_base", (fx, -0.02, fz), 0.072, 0.052, 0.085, 12, mats["iron"])
    add_cone("flag_collar", (fx, 0.055, fz), 0.046, 0.046, 0.045, 12, mats["brass"])
    add_cone("flag_pole", (fx, 0.04, fz), 0.020, 0.018, 1.92, 10, mats["brass"])
    add_cone("flag_finial", (fx, 1.93, fz), 0.042, 0.008, 0.075, 10, mats["copper"])
    add_box("flag_trim", (fx + 0.02, 1.72, fz), (0.05, 0.31, 0.028), mats["brass"])
    add_box("flag_pennant", (fx + 0.27, 1.72, fz), (0.54, 0.30, 0.022), mats["pennant"], bevel=0.004)

    # 8. Wrought-iron guardrails along north & west edges
    add_box("rail_north_bot", (1.70, 0.08, -7.28), (8.40, 0.032, 0.036), mats["iron"])
    add_box("rail_north_mid", (1.70, 0.444, -7.28), (8.40, 0.032, 0.036), mats["iron"])
    add_box("rail_north_top", (1.70, 0.84, -7.28), (8.48, 0.054, 0.064), mats["iron"], bevel=0.01)
    for i in range(5):
        px = -2.50 + i * 2.10
        add_box(f"rail_north_p{i}", (px, 0.39, -7.28), (0.058, 0.96, 0.058), mats["iron"])

    add_box("rail_west_bot", (-5.92, 0.08, 1.80), (0.036, 0.032, 11.40), mats["iron"])
    add_box("rail_west_mid", (-5.92, 0.444, 1.80), (0.036, 0.032, 11.40), mats["iron"])
    add_box("rail_west_top", (-5.92, 0.84, 1.80), (0.064, 0.054, 11.48), mats["iron"], bevel=0.01)
    for i in range(6):
        pz = -3.90 + i * 2.28
        add_box(f"rail_west_p{i}", (-5.92, 0.39, pz), (0.058, 0.96, 0.058), mats["iron"])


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
    # The new pendant seats directly in the arch above the old lamp.
    if obj.name.startswith("arch_pend_"):
        return False


def details(hole):
    """Three punched copper lanterns hang from a double brass arch."""
    def height(z):
        return 3.631 - 1.072*((z+4.3)/2.7)**2

    for side in (-1, 1):
        x = .9 + side*.161
        path = [(x, z, height(z)+.066) for z in (-7+i*.3375 for i in range(17))]
        for a,b in zip(path,path[1:]):
            s.beam('Gold',a,b,.048,.068)
    for z in (-7,-1.6):
        s.box('Patina',.9,z,1.93,2.16,.529,.533)
        s.box('Gold',.9,z,1.91,1.973,.55,.55)
        s.box('Gold',.9,z,2.127,2.183,.55,.55)

    # The pier sconces step out from a graduated limestone and bronze capital.
    for z in (-7,-1.6):
        for side in (-1,1):
            x=.9+side*.271
            s.box('Iron',x,z,.851,1.785,.075,.298)
            s.box('Lamp',x+side*.039,z,.928,1.705,.07,.207)
            s.box('Gold',x+side*.066,z,1.31,1.375,.062,.24)
            for h in (.91,1.70):
                s.box('Gold',x+side*.045,z,h-.047,h+.047,.122,.292)
    for i,z in enumerate((-5.64,-4.3,-2.96)):
        h = 1.86 if i==1 else 2.018
        k = 1.15 if i==1 else .84
        s.rod('Iron',(.9,z,h+.71*k),(.9,z,height(z)+.03),.029,7)
        s.lathe('Gold',.9,z,[(h-.073*k,.029*k),(h+.045*k,.214*k),(h+.12*k,.215*k)],8,False)
        s.lathe('Lamp',.9,z,[(h+.11*k,.184*k),(h+.49*k,.242*k)],8,False,pi/8)
        for j in range(8):
            a = pi/8+j*pi/4
            def corner(radius,height):
                return (.9+k*radius*cos(a),z+k*radius*sin(a),h+k*height)
            s.rod('Bronze',corner(.186,.092),corner(.249,.51),.018,4)
        s.lathe('Copper',.9,z,[(h+.481*k,.317*k),(h+.532*k,.31*k),(h+.677*k,.102*k)],8,False)
        s.lathe('Gold',.9,z,[(h+.631*k,.078*k),(h+.732*k,.091*k),(h+.827*k,.04*k)],8)
        s.lathe('Patina',.9,z,[(h+.507*k,.316*k),(h+.553*k,.292*k)],8)
        s.lathe('Gold',.9,z,[(height(z)+.058,.081),(height(z)+.18,.123),(height(z)+.278,.052)],8)


def main():
    build()
    if "--original" in sys.argv:
        export_hole_gltf(parse_out_path())
        return
    s.finish(HERE, parse_out_path(), "~census-lark", 18, details, edit=edit)


if __name__ == "__main__":
    main()
