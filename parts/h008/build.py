"""Procedural Blender 5.3 builder for Skyline Rooftop Mini-Golf hole h008 (Greenhouse Glass Gate).

Original course by ~rooftop-architect under CC-BY-4.0.
Source https://github.com/loopfunder/skyline-golf/pull/20
Restored geometry, ornament and materials by ~loopfunder-team.
Rebuild from a checkout with Blender 5.3
  blender -b --factory-startup --disable-autoexec --offline-mode -t 2 -P parts/h008/build.py

Use -- --original --out original.gltf to inspect the first edition.
Run headless:
  blender --background --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 \
    --python parts/h008/build.py -- --out parts/h008/hole.gltf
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
from mathutils import Euler, Vector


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
        "metal_norm": make_image(
            "metal_normal", sz,
            lambda u, v: (
                0.5 + 0.08 * (fbm(u + 0.01, v, 8, 2, 13) - fbm(u - 0.01, v, 8, 2, 13)),
                0.5 + 0.08 * (fbm(u, v + 0.01, 8, 2, 13) - fbm(u, v - 0.01, 8, 2, 13)),
                0.98,
            ),
            non_color=True,
        ),
        "metal_alb": make_image(
            "metal_albedo", sz,
            lambda u, v: (lambda n: (0.86 + 0.12 * n, 0.86 + 0.12 * n, 0.88 + 0.10 * n))(fbm(u, v, 8, 3, 19)),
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
        "turf_alb": make_image(
            "turf_albedo", sz,
            lambda u, v: (
                lambda s, n: (0.04 + 0.02 * s + 0.01 * n, 0.17 + 0.04 * s + 0.02 * n, 0.05 + 0.02 * s + 0.01 * n)
            )(0.5 + 0.5 * math.sin(v * math.pi * 6.0), fbm(u, v, 16, 3, 89)),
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
        "iron": make_pbr_material(
            "WroughtIronCharcoal", (0.045, 0.050, 0.056), 0.88, 0.34,
            base_tex=tex["metal_alb"], normal_tex=tex["metal_norm"]
        ),
        "oiled_cedar": make_pbr_material(
            "WarmOiledCedar", None, 0.0, 0.68, base_tex=tex["cedar_alb"], normal_tex=tex["cedar_norm"]
        ),
        "brass": make_pbr_material("AgedBrushedBrass", (0.58, 0.40, 0.13), 0.92, 0.22, base_tex=tex["metal_alb"]),
        "glass": make_pbr_material("ConservatoryGlass", (0.022, 0.056, 0.068), 0.26, 0.06),
        "bronze": make_pbr_material(
            "PatinatedBronze", (0.16, 0.115, 0.062), 0.86, 0.30,
            base_tex=tex["metal_alb"], normal_tex=tex["metal_norm"]
        ),
        "tungsten": make_pbr_material(
            "WarmTungstenGlass", (0.98, 0.74, 0.34), 0.0, 0.18,
            emission_color=(1.0, 0.80, 0.42), emission_strength=2.5
        ),
        "cup_well": make_pbr_material("RecessedCupWell", (0.008, 0.008, 0.010), 0.0, 0.96),
        "turf": make_pbr_material("NaturalPuttingTurf", None, 0.0, 0.89, base_tex=tex["turf_alb"]),
        "pennant": make_pbr_material("PennantCrimson", (0.42, 0.032, 0.024), 0.0, 0.60),
        "verdigris": make_pbr_material("VerdigrisCopper", (0.075, 0.185, 0.14), 0.68, 0.40, base_tex=tex["metal_alb"]),
        "limestone": make_pbr_material(
            "DressedLimestone", (0.44, 0.39, 0.32), 0.0, 0.78,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "granite": make_pbr_material(
            "WeatheredGranite", (0.18, 0.188, 0.198), 0.0, 0.84,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "terracotta": make_pbr_material(
            "KilnTerracotta", (0.34, 0.115, 0.055), 0.0, 0.80,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "boxwood_olive": make_pbr_material("BoxwoodOlive", (0.044, 0.122, 0.034), 0.0, 0.85),
        "boxwood_deep": make_pbr_material("BoxwoodDeep", (0.022, 0.088, 0.026), 0.0, 0.88),
        "dark_cedar": make_pbr_material(
            "DarkAgedCedar", (0.46, 0.35, 0.26), 0.0, 0.76, base_tex=tex["cedar_alb"], normal_tex=tex["cedar_norm"]
        ),
        "tee_mat": make_pbr_material("WovenTeeMat", (0.018, 0.055, 0.028), 0.0, 0.94),
        "bevel_glass": make_pbr_material("ConservatoryBevelGlass", (0.052, 0.105, 0.118), 0.34, 0.09),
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


def add_box(name: str, center_gltf, size_gltf, mat, rot_x: float = 0.0, rot_y: float = 0.0, rot_z: float = 0.0, bevel: float = 0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size_gltf
    bmesh.ops.scale(bm, vec=(sx, sz, sy), verts=bm.verts)
    if "--original" not in sys.argv and name.startswith(('perimeter_', 'lantern_', 'wing_', 'planter_')):
        bevel = 0.0
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES", clamp_overlap=True)
    return finalize_bmesh(name, bm, mat, location=gltf_to_blender(*center_gltf), rot_euler=(rot_x, -rot_z, -rot_y))


def add_cone(name: str, base_gltf, r1: float, r2: float, height: float, segments: int, mat, rot_x: float = 0.0, rot_y: float = 0.0, center_y: bool = False):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=r1, radius2=r2, depth=height)
    if not center_y:
        bmesh.ops.translate(bm, vec=(0.0, 0.0, height * 0.5), verts=bm.verts)
    return finalize_bmesh(name, bm, mat, location=gltf_to_blender(*base_gltf), rot_euler=(rot_x, 0.0, -rot_y))


def add_torus(name: str, center_gltf, major_r: float, minor_r: float, major_segs: int, minor_segs: int, mat, euler_gltf):
    bm = bmesh.new()
    rings = []
    for i in range(major_segs):
        a = (i / major_segs) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(minor_segs):
            b = (j / minor_segs) * math.tau
            r = major_r + minor_r * math.cos(b)
            z = minor_r * math.sin(b)
            ring.append(bm.verts.new((r * ca, r * sa, z)))
        rings.append(ring)
    for i in range(major_segs):
        i2 = (i + 1) % major_segs
        for j in range(minor_segs):
            j2 = (j + 1) % minor_segs
            bm.faces.new([rings[i][j], rings[i2][j], rings[i2][j2], rings[i][j2]])
    return finalize_bmesh(name, bm, mat, location=gltf_to_blender(*center_gltf), rot_euler=euler_gltf)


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
    add_box(f"{name}_plinth", (mx, 0.04, mz), (length + 0.03, 0.10, 0.28), mats["granite"], rot_y=angle, bevel=0.01)
    add_box(f"{name}_body", (mx, 0.17, mz), (length, 0.34, 0.24), mats["limestone"], rot_y=angle, bevel=0.015)
    add_box(f"{name}_cap", (mx, 0.368, mz), (length + 0.04, 0.056, 0.294), mats["oiled_cedar"], rot_y=angle, bevel=0.01)


def add_wing(prefix: str, cx: float, mats: dict):
    cz = 1.40
    add_box(f"{prefix}_plinth", (cx, -0.54, cz), (2.60, 0.42, 1.99), mats["granite"], bevel=0.02)
    add_box(f"{prefix}_step", (cx, -0.20, cz), (2.33, 0.32, 1.72), mats["limestone"], bevel=0.02)
    add_box(f"{prefix}_knee", (cx, 0.36, cz), (2.05, 0.72, 1.44), mats["limestone"], bevel=0.02)
    add_box(f"{prefix}_sill", (cx, 0.76, cz), (2.14, 0.08, 1.53), mats["oiled_cedar"], bevel=0.012)
    add_box(f"{prefix}_glass_bevel", (cx, 1.44, cz), (1.95, 1.30, 1.34), mats["bevel_glass"], bevel=0.015)
    add_box(f"{prefix}_glass_core", (cx, 1.44, cz), (1.89, 1.24, 1.39), mats["glass"])
    for sx in (-1, 1):
        for sz in (-1, 1):
            add_box(f"{prefix}_col_{sx}_{sz}", (cx + sx * 0.975, 1.44, cz + sz * 0.67), (0.09, 1.36, 0.09), mats["iron"])
    for sz in (-1, 1):
        add_box(f"{prefix}_mul_z_{sz}", (cx, 1.44, cz + sz * 0.67), (0.054, 1.36, 0.064), mats["iron"])
    add_box(f"{prefix}_transom", (cx, 1.482, cz), (2.07, 0.054, 1.46), mats["iron"])
    add_box(f"{prefix}_eave", (cx, 2.13, cz), (2.19, 0.10, 1.58), mats["iron"], bevel=0.012)
    add_box(f"{prefix}_cedar_fascia", (cx, 2.19, cz), (2.15, 0.054, 1.54), mats["oiled_cedar"])

    pitch = 2.0 * math.asin(0.392)
    for zs in (-1, 1):
        rz = cz + zs * 0.374
        ang = zs * pitch
        add_box(f"{prefix}_roof_gl_{zs}", (cx, 2.60, rz), (2.01, 0.046, 1.082), mats["glass"], rot_x=ang)
        add_box(f"{prefix}_purlin_{zs}", (cx, 2.628, rz), (2.07, 0.040, 0.046), mats["iron"], rot_x=ang)
        for ri, rx_off in enumerate((-0.9225, -0.3075, 0.3075, 0.9225)):
            add_box(f"{prefix}_rafter_{zs}_{ri}", (cx + rx_off, 2.625, rz), (0.050, 0.060, 1.142), mats["iron"], rot_x=ang)

    add_box(f"{prefix}_ridge", (cx, 3.02, cz), (2.15, 0.08, 0.08), mats["iron"])
    add_box(f"{prefix}_crest_bar", (cx, 3.12, cz), (1.804, 0.036, 0.036), mats["bronze"])
    for ci, cx_off in enumerate((-0.82, 0.0, 0.82)):
        add_cone(f"{prefix}_crest_{ci}", (cx + cx_off, 3.06, cz), 0.036, 0.008, 0.26, 6, mats["brass"])


def add_lantern(prefix: str, x: float, z: float, mats: dict):
    add_box(f"{prefix}_ped", (x, 0.14, z), (0.38, 0.38, 0.38), mats["limestone"], bevel=0.02)
    add_box(f"{prefix}_ped_cap", (x, 0.34, z), (0.44, 0.06, 0.44), mats["limestone"], bevel=0.012)
    add_cone(f"{prefix}_post", (x, 0.36, z), 0.055, 0.050, 1.06, 8, mats["iron"])
    add_box(f"{prefix}_tray", (x, 1.42, z), (0.26, 0.05, 0.26), mats["brass"], bevel=0.01)
    add_box(f"{prefix}_glass", (x, 1.57, z), (0.20, 0.26, 0.20), mats["tungsten"])
    add_cone(f"{prefix}_hood", (x, 1.70, z), 0.22, 0.03, 0.20, 4, mats["verdigris"], rot_y=math.pi / 4.0)
    add_cone(f"{prefix}_finial", (x, 1.88, z), 0.028, 0.006, 0.08, 6, mats["brass"])


def add_planter(prefix: str, x: float, z: float, mats: dict):
    add_box(f"{prefix}_base", (x, 0.006, z), (0.70, 0.11, 0.70), mats["limestone"], bevel=0.015)
    add_box(f"{prefix}_body", (x, 0.218, z), (0.626, 0.368, 0.626), mats["terracotta"], bevel=0.018)
    add_box(f"{prefix}_rim", (x, 0.42, z), (0.70, 0.064, 0.70), mats["limestone"], bevel=0.012)
    add_box(f"{prefix}_soil", (x, 0.438, z), (0.534, 0.036, 0.534), mats["dark_cedar"])
    add_cone(f"{prefix}_bush_lo", (x, 0.438, z), 0.25, 0.15, 0.24, 10, mats["boxwood_deep"])
    add_cone(f"{prefix}_bush_hi", (x, 0.641, z), 0.19, 0.04, 0.184, 10, mats["boxwood_olive"])


def add_rail(prefix: str, pts_xz: list[tuple[float, float]], mats: dict):
    for i, (px, pz) in enumerate(pts_xz):
        add_box(f"{prefix}_p{i}", (px, 0.32, pz), (0.05, 0.76, 0.05), mats["iron"])
    x0, z0 = pts_xz[0]
    x1, z1 = pts_xz[-1]
    mx, mz = (x0 + x1) * 0.5, (z0 + z1) * 0.5
    ln = math.hypot(x1 - x0, z1 - z0)
    ang = math.atan2(z1 - z0, x1 - x0)
    add_box(f"{prefix}_mid", (mx, 0.334, mz), (ln, 0.03, 0.03), mats["iron"], rot_y=ang)
    add_box(f"{prefix}_top", (mx, 0.68, mz), (ln, 0.046, 0.046), mats["iron"], rot_y=ang)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "--original" in sys.argv:
        mats = make_materials(make_textures())
    else:
        tokens = {
            "iron": "WroughtIronCharcoal",
            "oiled_cedar": "WarmOiledCedar",
            "brass": "AgedBrushedBrass",
            "glass": "ConservatoryGlass",
            "bronze": "PatinatedBronze",
            "tungsten": "WarmTungstenGlass",
            "cup_well": "RecessedCupWell",
            "turf": "NaturalPuttingTurf",
            "pennant": "PennantCrimson",
            "verdigris": "VerdigrisCopper",
            "limestone": "DressedLimestone",
            "granite": "WeatheredGranite",
            "terracotta": "KilnTerracotta",
            "boxwood_olive": "BoxwoodOlive",
            "boxwood_deep": "BoxwoodDeep",
            "dark_cedar": "DarkAgedCedar",
            "tee_mat": "WovenTeeMat",
            "bevel_glass": "ConservatoryBevelGlass",
        }
        mats = {key: bpy.data.materials.new(token) for key, token in tokens.items()}

    # 1. Diamond deck, limestone step & putting turf (CCW in glTF XZ)
    d_poly = [
        (-2.6, 8.8), (2.6, 8.8), (2.6, 1.4), (5.2, -3.5),
        (2.0, -8.8), (-2.0, -8.8), (-5.2, -3.5), (-2.6, 1.4),
    ]
    add_prism_xz("rooftop_granite_base", offset_poly_xz(d_poly, 0.72), -0.74, -0.34, mats["granite"])
    add_prism_xz("rooftop_limestone_step", offset_poly_xz(d_poly, 0.42), -0.36, -0.04, mats["limestone"])
    add_prism_xz("fairway_turf", d_poly, -0.05, 0.0, mats["turf"])

    # 2. Limestone & cedar perimeter walls
    for i in range(len(d_poly)):
        x1, z1 = d_poly[i]
        x2, z2 = d_poly[(i + 1) % len(d_poly)]
        add_wall(f"perimeter_wall_{i}", x1, z1, x2, z2, mats)

    # 3. Twin conservatory gatehouse wings
    add_wing("wing_west", -2.175, mats)
    add_wing("wing_east", 2.175, mats)

    # 4. Barrel-vaulted conservatory glass arch spanning x=[-1.38, 1.38] at z=1.40
    cz = 1.40
    for sx in (-1, 1):
        for sz in (-1, 1):
            add_box(f"arch_brace_{sx}_{sz}", (sx * 1.05, 1.92, cz + sz * 0.64), (0.34, 0.054, 0.054), mats["iron"], rot_z=-sx * 0.78)

    r_cedar, r_glass, r_rib = 1.18, 1.31, 1.37
    for i in range(10):
        t_m = (i + 0.5) / 10.0 * math.pi
        ang = t_m - math.pi * 0.5
        seg_w = math.pi * r_rib / 10.0 + 0.04
        cx_c = math.cos(t_m) * r_cedar
        cy_c = 2.06 + math.sin(t_m) * r_cedar
        add_box(f"arch_cedar_{i}", (cx_c, cy_c, cz), (math.pi * r_cedar / 10.0 + 0.03, 0.12, 1.28), mats["oiled_cedar"], rot_z=ang)

        cx_g = math.cos(t_m) * r_glass
        cy_g = 2.06 + math.sin(t_m) * r_glass
        add_box(f"arch_glass_{i}", (cx_g, cy_g, cz), (math.pi * r_glass / 10.0 + 0.03, 0.05, 1.32), mats["glass"], rot_z=ang)

        cx_r = math.cos(t_m) * r_rib
        cy_r = 2.06 + math.sin(t_m) * r_rib
        add_box(f"arch_rib_f_{i}", (cx_r, cy_r, cz + 0.69), (seg_w, 0.12, 0.12), mats["iron"], rot_z=ang)
        add_box(f"arch_rib_b_{i}", (cx_r, cy_r, cz - 0.69), (seg_w, 0.12, 0.12), mats["iron"], rot_z=ang)
        add_box(f"arch_rib_m_{i}", (cx_r, cy_r, cz), (seg_w, 0.09, 0.06), mats["iron"], rot_z=ang)

    for k in range(1, 10):
        tk = k / 10.0 * math.pi
        add_box(f"arch_purlin_{k}", (math.cos(tk) * 1.42, 2.06 + math.sin(tk) * 1.42, cz), (0.054, 0.054, 1.50), mats["iron"])

    add_box("arch_crown_bar", (0.0, 3.55, cz), (0.12, 0.10, 1.60), mats["iron"], bevel=0.01)
    for fi, fz in enumerate((0.766, 1.40, 2.034)):
        add_cone(f"arch_crown_fin_{fi}", (0.0, 3.59, fz), 0.045, 0.008, 0.36, 8, mats["brass"])

    add_cone("arch_lantern_rod", (0.0, 2.71, cz), 0.022, 0.022, 0.56, 8, mats["iron"])
    add_cone("arch_lantern_cap", (0.0, 2.63, cz), 0.21, 0.04, 0.14, 6, mats["bronze"])
    add_cone("arch_lantern_glass", (0.0, 2.41, cz), 0.16, 0.16, 0.24, 6, mats["tungsten"])
    add_cone("arch_lantern_bot", (0.0, 2.36, cz), 0.15, 0.06, 0.08, 6, mats["brass"])

    # 5. Central sundial & armillary planter bumper at (0, -3.5)
    bx, bz = 0.0, -3.5
    add_cone("sundial_base", (bx, -0.02, bz), 0.734, 0.72, 0.16, 8, mats["granite"])
    add_cone("sundial_wall", (bx, 0.14, bz), 0.684, 0.684, 0.44, 8, mats["limestone"])
    add_cone("sundial_coping", (bx, 0.58, bz), 0.749, 0.749, 0.09, 8, mats["oiled_cedar"])
    add_cone("sundial_soil", (bx, 0.62, bz), 0.576, 0.576, 0.06, 8, mats["dark_cedar"])
    add_cone("sundial_foliage", (bx, 0.65, bz), 0.547, 0.48, 0.18, 10, mats["boxwood_deep"])
    add_cone("sundial_ped", (bx, 0.65, bz), 0.18, 0.16, 0.52, 8, mats["limestone"])
    add_cone("sundial_cap", (bx, 1.15, bz), 0.22, 0.22, 0.06, 8, mats["brass"])
    add_cone("armillary_stem", (bx, 1.20, bz), 0.038, 0.034, 0.38, 8, mats["bronze"])
    add_torus("armillary_ring_1", (bx, 1.48, bz), 0.22, 0.020, 16, 6, mats["brass"], (0.65, 0.12, -0.35))
    add_torus("armillary_ring_2", (bx, 1.48, bz), 0.20, 0.018, 16, 6, mats["bronze"], (-0.60, 0.35, -1.25))
    add_cone("armillary_gnomon", (bx, 1.50, bz), 0.011, 0.008, 0.54, 6, mats["brass"], rot_x=0.45, center_y=True)

    # 6. Tee, bench, cup & flagstick
    tx, tz = 0.0, 7.1
    add_box("tee_mat_frame", (tx, 0.008, tz), (1.22, 0.016, 0.68), mats["oiled_cedar"], bevel=0.004)
    add_box("tee_mat_pad", (tx, 0.016, tz), (1.10, 0.012, 0.56), mats["tee_mat"])
    add_cone("tee_marker_l", (tx - 0.44, 0.02, tz), 0.045, 0.032, 0.055, 12, mats["brass"])
    add_cone("tee_marker_r", (tx + 0.44, 0.02, tz), 0.045, 0.032, 0.055, 12, mats["brass"])

    add_box("tee_bench_leg_0", (-0.68, 0.17, 9.20), (0.08, 0.44, 0.44), mats["iron"])
    add_box("tee_bench_leg_1", (0.68, 0.17, 9.20), (0.08, 0.44, 0.44), mats["iron"])
    for si, sz in enumerate((9.06, 9.20, 9.34)):
        add_box(f"tee_bench_slat_{si}", (0.0, 0.40, sz), (1.72, 0.054, 0.11), mats["oiled_cedar"], bevel=0.01)

    cx, cz = 0.0, -6.9
    add_cone("cup_rim", (cx, -0.004, cz), 0.275, 0.275, 0.022, 18, mats["brass"])
    add_cone("cup_well", (cx, -0.001, cz), 0.225, 0.225, 0.024, 18, mats["cup_well"])

    fx, fz = 0.0, -7.24
    add_cone("flag_base", (fx, -0.01, fz), 0.065, 0.048, 0.08, 10, mats["brass"])
    add_cone("flag_pole", (fx, 0.0, fz), 0.020, 0.018, 1.92, 8, mats["brass"])
    add_cone("flag_finial", (fx, 1.90, fz), 0.042, 0.008, 0.07, 8, mats["brass"])
    add_box("flag_pennant", (fx + 0.27, 1.72, fz), (0.50, 0.28, 0.018), mats["pennant"], bevel=0.004)

    # 7. Lanterns, planters & guardrails
    for idx, (lx, lz) in enumerate([(-2.95, 9.10), (2.95, 9.10), (-5.55, -3.50), (5.55, -3.50)]):
        add_lantern(f"lantern_{idx}", lx, lz, mats)

    for idx, (px, pz) in enumerate([(-2.95, 5.20), (2.95, 5.20), (-2.30, -9.10), (2.30, -9.10)]):
        add_planter(f"planter_{idx}", px, pz, mats)

    add_rail("rail_2", [(3.02, 1.505), (4.351, -1.004), (5.683, -3.513)], mats)
    add_rail("rail_3", [(5.683, -3.513), (4.534, -5.416), (3.386, -7.318), (2.237, -9.22)], mats)
    add_rail("rail_4", [(2.237, -9.22), (0.0, -9.22), (-2.237, -9.22)], mats)
    add_rail("rail_5", [(-2.237, -9.22), (-3.386, -7.318), (-4.534, -5.416), (-5.683, -3.513)], mats)
    add_rail("rail_6", [(-5.683, -3.513), (-4.351, -1.004), (-3.02, 1.505)], mats)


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
    """Vines and cut jewel panes pick out both faces of the glasshouse."""
    for sign in (-1, 1):
        cx=2.175*sign
        s.box('Gold',cx,1.4,2.979,3.044,2.09,.086)
        for x in (cx-.924,cx+.924):
            s.lathe('Gold',x,1.4,[(3.032,.075),(3.119,.113),(3.311,.024)],8,False)
        for side in (-1,1):
            z=1.40+.700*side
            s.box('Gold',cx,z,.80,.857,2.026,.108)
            s.box('Patina',cx,z,1.948,2.007,2.026,.091)
            for j in range(3):
                x=cx+(j-1)*.61
                pts=[(x-.254,z,1.409),(x,z,.946),(x+.254,z,1.409),(x,z,1.877)]
                for a,b in zip(pts,pts[1:]+pts[:1]):
                    s.beam('Gold',a,b,.023,.033)
                panes=[(x+.68*(u-x),z+side*.001,1.409+.68*(v-1.409)) for u,_,v in pts]
                if side==1:
                    panes.reverse()
                s.store('Turquoise' if j==1 else 'Reed',panes,[(0,1,2,3)])
            s.vines(cx+.78*sign,z,2.195,.101,.95,1.33*sign+side,'Rose',4)
            s.vines(cx-.79*sign,z,2.195,.071,.56,.87*sign-side,'Ivory',2)
    for side in (-1,1):
        p=[(1.186*cos(t),1.4+side*.627,2.055+1.186*sin(t)) for t in (pi*i/14 for i in range(15))]
        for a,b in zip(p,p[1:]):
            s.beam('Gold',a,b,.052,.089)

    # Radial spindles physically join the previously floating armillary bands.
    for j in range(10):
        a=tau*j/10
        s.rod('Gold',(0,-3.5,1.48),(.223*cos(a),-3.5+.223*sin(a),1.48),.017,5)
    s.lathe('Lamp',0,-3.5,[(1.433,.061),(1.481,.091),(1.55,.035)],9)


def main():
    build()
    if "--original" in sys.argv:
        export_hole_gltf(parse_out_path())
        return
    s.finish(HERE, parse_out_path(), "~rooftop-architect", 20, details)


if __name__ == "__main__":
    main()
