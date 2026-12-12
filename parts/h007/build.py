"""Procedural Blender 5.3 builder for Skyline Rooftop Mini-Golf hole h007 (Chimney Stack Chicane).

Original course by ~rooftop-architect under CC-BY-4.0.
Source https://github.com/loopfunder/skyline-golf/pull/21
Restored geometry, ornament and materials by ~loopfunder-team.
Rebuild from a checkout with Blender 5.3
  blender -b --factory-startup --disable-autoexec --offline-mode -t 2 -P parts/h007/build.py

Use -- --original --out original.gltf to inspect the first edition.
Run headless:
  blender --background --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 \
    --python parts/h007/build.py -- --out parts/h007/hole.gltf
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


def brick_pattern(u: float, v: float) -> tuple[float, float]:
    rows = 8.0
    cols = 4.0
    ry = v * rows
    row = int(math.floor(ry))
    fy = ry - row
    rx = u * cols + (0.5 if row % 2 else 0.0)
    col = int(math.floor(rx))
    fx = rx - col
    mortar = 1.0 if (fy < 0.12 or fy > 0.94 or fx < 0.06 or fx > 0.96) else 0.0
    shade = 0.72 + 0.25 * hash2(col, row, 41) + 0.08 * fbm(u, v, 8, 2, 17)
    return shade, mortar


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
        "brick_norm": make_image(
            "brick_normal", sz,
            lambda u, v: (
                0.5 + 0.18 * (brick_pattern(u + 0.01, v)[1] - brick_pattern(u - 0.01, v)[1]),
                0.5 + 0.18 * (brick_pattern(u, v + 0.01)[1] - brick_pattern(u, v - 0.01)[1]),
                0.98,
            ),
            non_color=True,
        ),
        "brick_alb": make_image(
            "brick_albedo", sz,
            lambda u, v: (
                lambda s, m: (0.45, 0.42, 0.39) if m > 0.5 else (0.52 * s, 0.17 * s, 0.08 * s)
            )(*brick_pattern(u, v)),
        ),
        "turf_alb": make_image(
            "turf_albedo", sz,
            lambda u, v: (
                lambda s, n: (0.04 + 0.02 * s + 0.01 * n, 0.17 + 0.04 * s + 0.02 * n, 0.05 + 0.02 * s + 0.01 * n)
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
            lambda u, v: (lambda g: (0.28 + 0.08 * g, 0.12 + 0.04 * g, 0.05 + 0.02 * g))(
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
    if base_tex is not None and base_color is not None:
        rgba = (*base_color[:3], base_color[3] if len(base_color) > 3 else 1.0)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = base_tex
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[6].default_value = rgba
        nt.links.new(tex.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    elif base_tex is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = base_tex
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        rgba = (*base_color[:3], base_color[3] if len(base_color) > 3 else 1.0)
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
            "WeatheredGranite", (0.18, 0.185, 0.195), 0.0, 0.84,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "cast_iron": make_pbr_material("CastIronFlue", (0.042, 0.045, 0.052), 0.86, 0.38, base_tex=tex["stone_alb"]),
        "copper": make_pbr_material("PatinatedCopper", (0.34, 0.155, 0.070), 0.88, 0.28, base_tex=tex["stone_alb"]),
        "brass": make_pbr_material("AgedBrushedBrass", (0.58, 0.40, 0.13), 0.92, 0.23, base_tex=tex["stone_alb"]),
        "clinker": make_pbr_material(
            "SootyClinkerBrick", (0.48, 0.40, 0.36), 0.0, 0.85,
            base_tex=tex["brick_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["brick_norm"]
        ),
        "limestone": make_pbr_material(
            "DressedLimestone", (0.42, 0.37, 0.30), 0.0, 0.78,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "kiln_brick": make_pbr_material(
            "AgedKilnBrick", None, 0.0, 0.84,
            base_tex=tex["brick_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["brick_norm"]
        ),
        "terracotta": make_pbr_material(
            "KilnTerracotta", (0.34, 0.11, 0.052), 0.0, 0.80,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "cup_well": make_pbr_material("RecessedCupWell", (0.008, 0.008, 0.010), 0.0, 0.96),
        "turf": make_pbr_material("NaturalPuttingTurf", None, 0.0, 0.89, base_tex=tex["turf_alb"]),
        "pennant": make_pbr_material("PennantCrimson", (0.42, 0.032, 0.024), 0.0, 0.60),
        "tungsten": make_pbr_material(
            "WarmTungstenGlass", (0.98, 0.74, 0.34), 0.0, 0.18,
            emission_color=(1.0, 0.80, 0.42), emission_strength=2.5
        ),
        "verdigris": make_pbr_material("VerdigrisCopper", (0.075, 0.18, 0.135), 0.68, 0.40, base_tex=tex["stone_alb"]),
        "oiled_cedar": make_pbr_material(
            "WarmOiledCedar", None, 0.0, 0.68, base_tex=tex["cedar_alb"], normal_tex=tex["cedar_norm"]
        ),
        "boxwood_olive": make_pbr_material("BoxwoodOlive", (0.042, 0.118, 0.032), 0.0, 0.85),
        "boxwood_deep": make_pbr_material("BoxwoodDeep", (0.022, 0.088, 0.026), 0.0, 0.88),
        "dark_cedar": make_pbr_material(
            "DarkAgedCedar", (0.45, 0.34, 0.25), 0.0, 0.76, base_tex=tex["cedar_alb"], normal_tex=tex["cedar_norm"]
        ),
        "tee_mat": make_pbr_material("WovenTeeMat", (0.018, 0.055, 0.028), 0.0, 0.94),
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


def add_box(name: str, center_gltf, size_gltf, mat, rot_y: float = 0.0, bevel: float = 0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size_gltf
    bmesh.ops.scale(bm, vec=(sx, sz, sy), verts=bm.verts)
    if "--original" not in sys.argv and name.startswith(('perimeter_', 'lantern_')):
        bevel = 0.0
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=(2 if "--original" in sys.argv else 1), affect="EDGES", clamp_overlap=True)
    return finalize_bmesh(name, bm, mat, location=gltf_to_blender(*center_gltf), rot_euler=(0.0, 0.0, -rot_y))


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


def add_wall(name: str, x1: float, z1: float, x2: float, z2: float, mats: dict):
    mx = (x1 + x2) * 0.5
    mz = (z1 + z2) * 0.5
    dx = x2 - x1
    dz = z2 - z1
    length = math.hypot(dx, dz) + 0.17
    angle = math.atan2(dz, dx)
    add_box(f"{name}_plinth", (mx, 0.04, mz), (length + 0.03, 0.10, 0.28), mats["limestone"], rot_y=angle, bevel=0.01)
    add_box(f"{name}_body", (mx, 0.17, mz), (length, 0.34, 0.24), mats["kiln_brick"], rot_y=angle, bevel=0.015)
    add_box(f"{name}_cap", (mx, 0.368, mz), (length + 0.04, 0.056, 0.294), mats["oiled_cedar"], rot_y=angle, bevel=0.01)


def add_chimney(prefix: str, cx: float, cz: float, hatch_x: float, pot_xs: list[float], extra_h: float, mats: dict):
    add_box(f"{prefix}_hearth", (cx, 0.19, cz), (2.65, 0.42, 2.00), mats["granite"], bevel=0.02)
    add_box(f"{prefix}_plinth_cap", (cx, 0.42, cz), (2.74, 0.076, 2.09), mats["limestone"], bevel=0.012)
    add_box(f"{prefix}_flashing", (cx, 0.49, cz), (2.53, 0.08, 1.90), mats["copper"], bevel=0.012)

    lo_h = 1.45 + extra_h * 0.55
    lo_cy = 0.449 + lo_h * 0.5
    add_box(f"{prefix}_shaft_lo", (cx, lo_cy, cz), (2.41, lo_h, 1.78), mats["kiln_brick"], bevel=0.02)
    for sx in (-1, 1):
        for sz in (-1, 1):
            add_box(f"{prefix}_pil_{sx}_{sz}", (cx + sx * 1.145, lo_cy, cz + sz * 0.83), (0.22, lo_h + 0.02, 0.22), mats["clinker"])

    h_sign = 1.0 if hatch_x > cx else -1.0
    add_box(f"{prefix}_hatch_frame", (hatch_x, 0.96, cz), (0.064, 0.58, 0.48), mats["cast_iron"], bevel=0.008)
    add_box(f"{prefix}_hatch_door", (hatch_x + h_sign * 0.028, 0.96, cz), (0.030, 0.44, 0.36), mats["clinker"])
    add_box(f"{prefix}_hatch_bar", (hatch_x + h_sign * 0.046, 0.96, cz), (0.026, 0.054, 0.38), mats["brass"])

    belt_y = 0.449 + lo_h + 0.06
    add_box(f"{prefix}_belt", (cx, belt_y, cz), (2.57, 0.13, 1.94), mats["limestone"], bevel=0.015)

    hi_h = 1.166 + extra_h * 0.45
    hi_cy = belt_y + 0.06 + hi_h * 0.5
    add_box(f"{prefix}_shaft_hi", (cx, hi_cy, cz), (2.11, hi_h, 1.54), mats["kiln_brick"], bevel=0.015)

    for zs in (-1, 1):
        az = cz + zs * 0.786
        add_box(f"{prefix}_arch_l_{zs}", (cx - 0.633, hi_cy + 0.02, az), (0.12, hi_h * 0.68, 0.036), mats["clinker"])
        add_box(f"{prefix}_arch_r_{zs}", (cx + 0.633, hi_cy + 0.02, az), (0.12, hi_h * 0.68, 0.036), mats["clinker"])
        add_box(f"{prefix}_arch_top_{zs}", (cx, hi_cy + hi_h * 0.36, az), (1.52, 0.11, 0.040), mats["limestone"])
        tz = cz + zs * 0.798
        add_box(f"{prefix}_tie_h_{zs}", (cx, hi_cy + 0.02, tz), (0.34, 0.054, 0.028), mats["cast_iron"])
        add_box(f"{prefix}_tie_v_{zs}", (cx, hi_cy + 0.02, tz), (0.054, 0.38, 0.028), mats["cast_iron"])

    soot_y = belt_y + 0.06 + hi_h - 0.12
    add_box(f"{prefix}_soot_band", (cx, soot_y, cz), (2.16, 0.22, 1.59), mats["clinker"])
    corb_y = soot_y + 0.19
    add_box(f"{prefix}_corbel1", (cx, corb_y, cz), (2.29, 0.14, 1.72), mats["kiln_brick"], bevel=0.015)
    corn_y = corb_y + 0.14
    add_box(f"{prefix}_cornice", (cx, corn_y, cz), (2.43, 0.15, 1.86), mats["limestone"], bevel=0.015)
    fl_y = corn_y + 0.10
    add_box(f"{prefix}_flaunch", (cx, fl_y, cz), (2.21, 0.09, 1.64), mats["granite"])

    pot_y = fl_y + 0.03
    for pi, px in enumerate(pot_xs):
        add_cone(f"{prefix}_pot_base_{pi}", (px, pot_y, cz), 0.215, 0.19, 0.15, 8, mats["terracotta"])
        add_cone(f"{prefix}_pot_body_{pi}", (px, pot_y + 0.13, cz), 0.18, 0.16, 0.43, 8, mats["terracotta"])
        add_cone(f"{prefix}_pot_lip_{pi}", (px, pot_y + 0.52, cz), 0.20, 0.18, 0.08, 8, mats["clinker"])
        add_cone(f"{prefix}_flue_collar_{pi}", (px, pot_y + 0.58, cz), 0.17, 0.17, 0.055, 8, mats["cast_iron"])
        for li, (dx, dz) in enumerate([(0.095, 0.095), (-0.095, 0.095), (-0.095, -0.095), (0.095, -0.095)]):
            add_box(f"{prefix}_flue_leg_{pi}_{li}", (px + dx, pot_y + 0.70, cz + dz), (0.026, 0.22, 0.026), mats["cast_iron"])
        add_cone(f"{prefix}_flue_louver_{pi}", (px, pot_y + 0.71, cz), 0.22, 0.22, 0.05, 8, mats["cast_iron"])
        add_cone(f"{prefix}_flue_hood_{pi}", (px, pot_y + 0.78, cz), 0.26, 0.04, 0.18, 8, mats["cast_iron"])
        add_cone(f"{prefix}_flue_fin_{pi}", (px, pot_y + 0.94, cz), 0.03, 0.008, 0.09, 6, mats["brass"])


def add_lantern(prefix: str, x: float, z: float, mats: dict):
    add_box(f"{prefix}_ped", (x, 0.14, z), (0.38, 0.38, 0.38), mats["limestone"], bevel=0.02)
    add_box(f"{prefix}_ped_cap", (x, 0.34, z), (0.44, 0.06, 0.44), mats["limestone"], bevel=0.012)
    add_cone(f"{prefix}_post", (x, 0.36, z), 0.055, 0.050, 1.02, 8, mats["cast_iron"])
    add_box(f"{prefix}_tray", (x, 1.38, z), (0.26, 0.05, 0.26), mats["brass"], bevel=0.01)
    add_box(f"{prefix}_glass", (x, 1.53, z), (0.20, 0.26, 0.20), mats["tungsten"])
    add_cone(f"{prefix}_hood", (x, 1.66, z), 0.22, 0.03, 0.20, 4, mats["verdigris"], rot_y=math.pi / 4.0)
    add_cone(f"{prefix}_finial", (x, 1.84, z), 0.028, 0.006, 0.08, 6, mats["brass"])


def add_planter(prefix: str, x: float, z: float, mats: dict):
    add_box(f"{prefix}_base", (x, 0.006, z), (0.70, 0.11, 0.70), mats["limestone"], bevel=0.015)
    add_box(f"{prefix}_body", (x, 0.218, z), (0.626, 0.368, 0.626), mats["terracotta"], bevel=0.018)
    add_box(f"{prefix}_rim", (x, 0.42, z), (0.70, 0.064, 0.70), mats["limestone"], bevel=0.012)
    add_box(f"{prefix}_soil", (x, 0.438, z), (0.534, 0.036, 0.534), mats["dark_cedar"])
    add_cone(f"{prefix}_bush_lo", (x, 0.438, z), 0.25, 0.15, 0.24, 10, mats["boxwood_deep"])
    add_cone(f"{prefix}_bush_hi", (x, 0.641, z), 0.19, 0.04, 0.184, 10, mats["boxwood_olive"])


def add_rail(prefix: str, pts_xz: list[tuple[float, float]], mats: dict):
    for i, (px, pz) in enumerate(pts_xz):
        add_box(f"{prefix}_p{i}", (px, 0.32, pz), (0.05, 0.76, 0.05), mats["cast_iron"])
    x0, z0 = pts_xz[0]
    x1, z1 = pts_xz[-1]
    mx, mz = (x0 + x1) * 0.5, (z0 + z1) * 0.5
    ln = math.hypot(x1 - x0, z1 - z0)
    ang = math.atan2(z1 - z0, x1 - x0)
    add_box(f"{prefix}_mid", (mx, 0.334, mz), (ln, 0.03, 0.03), mats["cast_iron"], rot_y=ang)
    add_box(f"{prefix}_top", (mx, 0.68, mz), (ln, 0.046, 0.046), mats["cast_iron"], rot_y=ang)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "--original" in sys.argv:
        mats = make_materials(make_textures())
    else:
        tokens = {
            "granite": "WeatheredGranite",
            "cast_iron": "CastIronFlue",
            "copper": "PatinatedCopper",
            "brass": "AgedBrushedBrass",
            "clinker": "SootyClinkerBrick",
            "limestone": "DressedLimestone",
            "kiln_brick": "AgedKilnBrick",
            "terracotta": "KilnTerracotta",
            "cup_well": "RecessedCupWell",
            "turf": "NaturalPuttingTurf",
            "pennant": "PennantCrimson",
            "tungsten": "WarmTungstenGlass",
            "verdigris": "VerdigrisCopper",
            "oiled_cedar": "WarmOiledCedar",
            "boxwood_olive": "BoxwoodOlive",
            "boxwood_deep": "BoxwoodDeep",
            "dark_cedar": "DarkAgedCedar",
            "tee_mat": "WovenTeeMat",
        }
        mats = {key: bpy.data.materials.new(token) for key, token in tokens.items()}

    # 1. S-bend deck, limestone step, and fairway turf (CCW in glTF XZ)
    s_poly = [
        (-2.4, 8.8), (1.4, 8.8), (1.4, 3.2), (4.2, 0.6), (4.2, -7.0),
        (2.4, -8.8), (-1.4, -8.8), (-1.4, -3.2), (-4.2, -0.6), (-4.2, 7.0),
    ]
    add_prism_xz("rooftop_granite_base", offset_poly_xz(s_poly, 0.72), -0.74, -0.34, mats["granite"])
    add_prism_xz("rooftop_limestone_step", offset_poly_xz(s_poly, 0.42), -0.36, -0.04, mats["limestone"])
    add_prism_xz("fairway_turf", s_poly, -0.05, 0.0, mats["turf"])

    # 2. Brick perimeter walls
    for i in range(len(s_poly)):
        x1, z1 = s_poly[i]
        x2, z2 = s_poly[(i + 1) % len(s_poly)]
        add_wall(f"perimeter_wall_{i}", x1, z1, x2, z2, mats)

    # 3. Twin corbeled chimney stacks
    add_chimney("chimney_west", -2.875, 2.10, -1.652, [-3.529, -2.221], 0.0, mats)
    add_chimney("chimney_east", 2.875, -2.10, 1.652, [2.221, 2.875, 3.529], 0.54, mats)

    # 4. Cast-iron bumper at (-0.25, -5.2)
    bx, bz = -0.25, -5.2
    add_cone("bumper_base", (bx, -0.02, bz), 0.416, 0.410, 0.12, 16, mats["granite"])
    add_cone("bumper_body", (bx, 0.08, bz), 0.40, 0.40, 0.58, 16, mats["cast_iron"])
    add_cone("bumper_ring_lo", (bx, 0.24, bz), 0.412, 0.412, 0.05, 16, mats["brass"])
    add_cone("bumper_ring_hi", (bx, 0.56, bz), 0.416, 0.416, 0.05, 16, mats["brass"])
    add_cone("bumper_cap", (bx, 0.65, bz), 0.432, 0.16, 0.18, 16, mats["copper"])

    # 5. Tee, bench, cup & flagstick
    tx, tz = -1.4, 7.1
    add_box("tee_mat_frame", (tx, 0.008, tz), (1.22, 0.016, 0.68), mats["oiled_cedar"], bevel=0.004)
    add_box("tee_mat_pad", (tx, 0.016, tz), (1.10, 0.012, 0.56), mats["tee_mat"])
    add_cone("tee_marker_l", (tx - 0.44, 0.02, tz), 0.045, 0.032, 0.055, 12, mats["brass"])
    add_cone("tee_marker_r", (tx + 0.44, 0.02, tz), 0.045, 0.032, 0.055, 12, mats["brass"])

    add_box("tee_bench_leg_0", (-1.18, 0.17, 9.18), (0.08, 0.44, 0.44), mats["cast_iron"])
    add_box("tee_bench_leg_1", (0.18, 0.17, 9.18), (0.08, 0.44, 0.44), mats["cast_iron"])
    for si, sz in enumerate((9.04, 9.18, 9.32)):
        add_box(f"tee_bench_slat_{si}", (-0.50, 0.40, sz), (1.72, 0.054, 0.11), mats["oiled_cedar"], bevel=0.01)

    cx, cz = 1.5, -7.1
    add_cone("cup_rim", (cx, -0.004, cz), 0.275, 0.275, 0.022, 18, mats["brass"])
    add_cone("cup_well", (cx, -0.001, cz), 0.225, 0.225, 0.024, 18, mats["cup_well"])

    fx, fz = 1.5, -7.44
    add_cone("flag_base", (fx, -0.01, fz), 0.065, 0.048, 0.08, 10, mats["brass"])
    add_cone("flag_pole", (fx, 0.0, fz), 0.020, 0.018, 1.92, 8, mats["brass"])
    add_cone("flag_finial", (fx, 1.90, fz), 0.042, 0.008, 0.07, 8, mats["brass"])
    add_box("flag_pennant", (fx + 0.27, 1.72, fz), (0.50, 0.28, 0.018), mats["pennant"], bevel=0.004)

    # 6. Lanterns, planters & segmented guardrails
    for idx, (lx, lz) in enumerate([(-4.52, 7.15), (1.72, 9.10), (4.52, -7.15), (-1.72, -9.10)]):
        add_lantern(f"lantern_{idx}", lx, lz, mats)

    for idx, (px, pz) in enumerate([(-4.52, -0.65), (4.52, 0.65), (1.75, 3.35), (-1.75, -3.35)]):
        add_planter(f"planter_{idx}", px, pz, mats)

    add_rail("rail_0", [(1.82, 9.22), (1.82, 6.302), (1.82, 3.383)], mats)
    add_rail("rail_1", [(1.82, 3.383), (4.62, 0.783)], mats)
    add_rail("rail_2", [(4.62, 0.783), (4.62, -1.869), (4.62, -4.522), (4.62, -7.174)], mats)
    add_rail("rail_3", [(-1.82, -9.22), (-1.82, -6.302), (-1.82, -3.383)], mats)
    add_rail("rail_4", [(-1.82, -3.383), (-4.62, -0.783)], mats)
    add_rail("rail_5", [(-4.62, -0.783), (-4.62, 1.869), (-4.62, 4.522), (-4.62, 7.174)], mats)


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


def details(hole):
    """Glazed brick diamonds mark the chimneys like a pair of station badges."""
    for sign, cx,cz,top in ((1,2.875,-2.10,4.08),(-1,-2.875,2.10,3.54)):
        for side in (-1, 1):
            # Diverging chevrons on the long sides of the upper fireboxes.
            for i in range(5):
                x=cx+(i-2)*.374
                height=top-.967
                def shape(mat,u,v,z):
                    corners=[(x-u,cz+side*z,height),(x,cz+side*z,height-v),
                             (x+u,cz+side*z,height),(x,cz+side*z,height+v)]
                    if side==1:
                        corners.reverse()
                    s.store(mat,corners,[(0,1,2,3)])
                shape('Ivory',.18,.369,.771)
                shape('Patina',.129,.289,.772)
                shape('Gold',.065,.152,.773)
            for x in (cx-.83,cx+.83):
                s.box('Limestone',x,cz+side*.77,top-1.77,top-1.455,.137,.094)
                s.box('Copper',x,cz+side*.786,top-1.54,top-1.416,.199,.102)

            # Lower furnace vents with a louvred face and rounded lintel.
            z = cz + side*.892
            s.box('Iron',cx,z,1.008,1.735,.806,.072)
            for j in range(7):
                s.box('Gold' if j in (0,6) else 'Copper',cx,z+side*.043,
                      1.044+j*.095,1.093+j*.095,.705,.039)
            for x in (cx-.435,cx+.435):
                s.box('Limestone',x,z,1.005,1.79,.075,.126)
            s.box('Limestone',cx,z,.945,1.048,1.064,.154)
            for j in range(7):
                a,b=pi*j/7,pi*(j+1)/7
                def crown(angle):
                    return (cx+.436*cos(angle),z,1.742+.30*sin(angle))
                s.beam('Ivory' if j==3 else 'Limestone',crown(a),crown(b),.103,.135)
            # Recess the existing cast-iron wall ties in an aged copper seat.
            h=3.04 if sign==1 else 2.622
            s.box('Copper',cx,cz+side*.78,h-.126,h+.126,.237,.047)
        for offset in ((-.654,0,.654) if sign==1 else (-.654,.654)):
            x=cx+offset
            s.lathe('Gold',x,cz,[(top+.364,.18),(top+.417,.188)],8)
            s.lathe('Copper',x,cz,[(top+.853,.176),(top+.949,.052)],8)


def main():
    build()
    if "--original" in sys.argv:
        export_hole_gltf(parse_out_path())
        return
    s.finish(HERE, parse_out_path(), "~rooftop-architect", 21, details)


if __name__ == "__main__":
    main()
