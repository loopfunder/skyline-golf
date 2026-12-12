"""Procedural Blender 5.3 builder for Skyline Rooftop Mini-Golf hole h004 (Skylight Chevron Run).

Original course by ~census-lark under CC-BY-4.0.
Source https://github.com/loopfunder/skyline-golf/pull/16
Restored geometry, ornament and materials by ~loopfunder-team.
Rebuild from a checkout with Blender 5.3
  blender -b --factory-startup --disable-autoexec --offline-mode -t 2 -P parts/h004/build.py

Use -- --original --out original.gltf to inspect the first edition.
Run headless:
  blender --background --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 \
    --python parts/h004/build.py -- --out parts/h004/hole.gltf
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
    nx0 = n00 + (n10 - n00) * sx
    nx1 = n01 + (n11 - n01) * sx
    return nx0 + (nx1 - nx0) * sy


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
            u = x * inv
            r, g, b = pixel_fn(u, v)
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
    stone_alb = make_image(
        "stone_albedo",
        sz,
        lambda u, v: (lambda n: (0.82 + 0.16 * n, 0.81 + 0.15 * n, 0.79 + 0.15 * n))(
            fbm(u, v, 8, 4, 11)
        ),
    )
    stone_rough = make_image(
        "stone_rough",
        sz,
        lambda u, v: (lambda r: (r, r, r))(0.68 + 0.24 * fbm(u, v, 8, 3, 23)),
        non_color=True,
    )
    stone_norm = make_image(
        "stone_normal",
        sz,
        lambda u, v: (
            0.5 + 0.14 * (fbm(u + 0.01, v, 8, 3, 37) - fbm(u - 0.01, v, 8, 3, 37)),
            0.5 + 0.14 * (fbm(u, v + 0.01, 8, 3, 37) - fbm(u, v - 0.01, 8, 3, 37)),
            0.98,
        ),
        non_color=True,
    )
    cedar_alb = make_image(
        "cedar_albedo",
        sz,
        lambda u, v: (lambda g: (0.76 + 0.22 * g, 0.72 + 0.20 * g, 0.68 + 0.18 * g))(
            0.5 + 0.5 * math.sin(v * math.pi * 16.0 + 3.2 * fbm(u, v, 4, 3, 53))
        ),
    )
    cedar_norm = make_image(
        "cedar_normal",
        sz,
        lambda u, v: (
            0.5 + 0.08 * (fbm(u + 0.01, v, 8, 2, 61) - fbm(u - 0.01, v, 8, 2, 61)),
            0.5 + 0.16 * math.cos(v * math.pi * 16.0 + 3.2 * fbm(u, v, 4, 3, 53)),
            0.98,
        ),
        non_color=True,
    )
    copper_alb = make_image(
        "copper_albedo",
        sz,
        lambda u, v: (lambda n: (0.84 + 0.14 * n, 0.86 + 0.12 * n, 0.84 + 0.14 * n))(
            fbm(u, v, 6, 3, 71)
        ),
    )
    turf_alb = make_image(
        "turf_albedo",
        sz,
        lambda u, v: (
            lambda s, n: (
                0.78 + 0.14 * s + 0.08 * n,
                0.82 + 0.14 * s + 0.06 * n,
                0.76 + 0.12 * s + 0.06 * n,
            )
        )(0.5 + 0.5 * math.sin(v * math.pi * 6.0), fbm(u, v, 16, 3, 89)),
    )
    return {
        "stone_alb": stone_alb,
        "stone_rough": stone_rough,
        "stone_norm": stone_norm,
        "cedar_alb": cedar_alb,
        "cedar_norm": cedar_norm,
        "copper_alb": copper_alb,
        "turf_alb": turf_alb,
    }


def make_pbr_material(
    name: str,
    base_color,
    metallic: float = 0.0,
    roughness: float = 0.65,
    emission_color=None,
    emission_strength: float = 0.0,
    base_tex=None,
    rough_tex=None,
    normal_tex=None,
    normal_strength: float = 0.35,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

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
        "limestone": make_pbr_material(
            "DressedLimestone", (0.27, 0.24, 0.19), 0.0, 0.78,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "copper": make_pbr_material(
            "PatinatedCopper", (0.25, 0.12, 0.055), 0.88, 0.30, base_tex=tex["copper_alb"]
        ),
        "granite": make_pbr_material(
            "WeatheredGranite", (0.11, 0.115, 0.125), 0.0, 0.84,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "brass": make_pbr_material(
            "AgedBrushedBrass", (0.48, 0.32, 0.095), 0.92, 0.24, base_tex=tex["copper_alb"]
        ),
        "verdigris": make_pbr_material(
            "VerdigrisCopper", (0.052, 0.145, 0.105), 0.72, 0.40, base_tex=tex["copper_alb"]
        ),
        "cup_well": make_pbr_material("RecessedCupWell", (0.008, 0.008, 0.010), 0.0, 0.95),
        "concrete": make_pbr_material(
            "RooftopConcrete", (0.09, 0.095, 0.105), 0.0, 0.90,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"]
        ),
        "turf": make_pbr_material(
            "EmeraldPuttingTurf", (0.018, 0.092, 0.028), 0.0, 0.90, base_tex=tex["turf_alb"]
        ),
        "iron": make_pbr_material("DarkWroughtIron", (0.032, 0.035, 0.042), 0.86, 0.36),
        "pennant": make_pbr_material("PennantCrimson", (0.38, 0.03, 0.022), 0.0, 0.62),
        "tungsten": make_pbr_material(
            "WarmTungstenGlass", (0.98, 0.68, 0.26), 0.0, 0.18,
            emission_color=(1.0, 0.65, 0.22), emission_strength=3.6
        ),
        "cedar": make_pbr_material(
            "AgedCedarTimber", (0.165, 0.062, 0.022), 0.0, 0.72,
            base_tex=tex["cedar_alb"], normal_tex=tex["cedar_norm"]
        ),
        "terracotta": make_pbr_material(
            "KilnTerracotta", (0.22, 0.062, 0.030), 0.0, 0.80,
            base_tex=tex["stone_alb"], rough_tex=tex["stone_rough"], normal_tex=tex["stone_norm"]
        ),
        "boxwood_deep": make_pbr_material(
            "BoxwoodDeep", (0.015, 0.065, 0.018), 0.0, 0.88, base_tex=tex["turf_alb"]
        ),
        "boxwood_olive": make_pbr_material(
            "BoxwoodOlive", (0.028, 0.088, 0.022), 0.0, 0.86, base_tex=tex["turf_alb"]
        ),
        "dark_cedar": make_pbr_material(
            "OiledDarkCedar", (0.088, 0.034, 0.014), 0.0, 0.68,
            base_tex=tex["cedar_alb"], normal_tex=tex["cedar_norm"]
        ),
        "sky_glass": make_pbr_material(
            "ArchitecturalSkylightGlass", (0.015, 0.032, 0.048), 0.22, 0.06
        ),
        "soffit": make_pbr_material(
            "AtriumWarmSoffit", (0.55, 0.34, 0.14), 0.0, 0.55,
            emission_color=(0.85, 0.527, 0.187), emission_strength=1.0
        ),
        "tee_mat": make_pbr_material(
            "WovenTeeMat", (0.012, 0.042, 0.022), 0.0, 0.94, base_tex=tex["turf_alb"]
        ),
    }


def apply_box_uv(bm: bmesh.types.BMesh, scale: float = 0.5):
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                uv = (co.x * scale, co.y * scale)
            elif ax >= ay and ax >= az:
                uv = (co.y * scale, co.z * scale)
            else:
                uv = (co.x * scale, co.z * scale)
            loop[uv_layer].uv = uv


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
    if "--original" not in sys.argv and name.startswith(('tee_',)):
        bevel = 0.0
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=(2 if "--original" in sys.argv else 1), affect="EDGES", clamp_overlap=True)
    return finalize_bmesh(name, bm, mat, location=gltf_to_blender(*center_gltf), rot_euler=(0.0, -rot_z, -rot_y))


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
    return finalize_bmesh(name, bm, mat)


def add_wall(name: str, x1: float, z1: float, x2: float, z2: float, height: float, mat_body, mat_cap, mat_plinth, width: float = 0.24):
    mx = (x1 + x2) * 0.5
    mz = (z1 + z2) * 0.5
    dx = x2 - x1
    dz = z2 - z1
    length = math.hypot(dx, dz) + width * 0.55
    angle = math.atan2(dz, dx)
    add_box(f"{name}_plinth", (mx, 0.015, mz), (length + 0.03, 0.09, width + 0.04), mat_plinth, rot_y=angle, bevel=0.012)
    add_box(f"{name}_body", (mx, height * 0.5 - 0.04, mz), (length, height, width), mat_body, rot_y=angle, bevel=0.018)
    add_box(f"{name}_cap", (mx, height - 0.006, mz), (length + 0.044, 0.068, width + 0.044), mat_cap, rot_y=angle, bevel=0.012)


def add_lantern(prefix: str, x: float, z: float, col_h: float, mats: dict):
    add_box(f"{prefix}_ped", (x, 0.18, z), (0.44, 0.48, 0.44), mats["limestone"], bevel=0.025)
    add_box(f"{prefix}_pedcap", (x, 0.43, z), (0.50, 0.06, 0.50), mats["granite"], bevel=0.015)
    add_cone(f"{prefix}_col", (x, 0.44, z), 0.071, 0.062, col_h, 12, mats["iron"])
    ry = 0.44 + col_h - 0.14
    add_cone(f"{prefix}_ring", (x, ry, z), 0.09, 0.09, 0.07, 12, mats["brass"])
    ly = 0.44 + col_h + 0.01
    add_box(f"{prefix}_lbase", (x, ly, z), (0.28, 0.07, 0.28), mats["brass"], bevel=0.015)
    gy = ly + 0.18
    add_box(f"{prefix}_glass", (x, gy, z), (0.20, 0.30, 0.20), mats["tungsten"])
    for sx in (-0.115, 0.115):
        for sz in (-0.115, 0.115):
            add_box(f"{prefix}_m_{sx:.2f}_{sz:.2f}", (x + sx, gy, z + sz), (0.028, 0.32, 0.028), mats["iron"])
    add_cone(f"{prefix}_roof", (x, gy + 0.14, z), 0.26, 0.04, 0.22, 4, mats["verdigris"], rot_y=math.pi / 4.0)
    add_cone(f"{prefix}_fin", (x, gy + 0.33, z), 0.045, 0.008, 0.11, 8, mats["brass"])


def add_planter(prefix: str, x: float, z: float, mats: dict):
    add_box(f"{prefix}_foot", (x, 0.0, z), (0.82, 0.12, 0.82), mats["limestone"], bevel=0.02)
    add_box(f"{prefix}_body", (x, 0.26, z), (0.74, 0.56, 0.74), mats["terracotta"], bevel=0.025)
    add_box(f"{prefix}_lip", (x, 0.55, z), (0.82, 0.07, 0.82), mats["limestone"], bevel=0.015)
    add_box(f"{prefix}_soil", (x, 0.51, z), (0.62, 0.08, 0.62), mats["dark_cedar"])
    add_cone(f"{prefix}_sh1", (x, 0.52, z), 0.26, 0.15, 0.36, 12, mats["boxwood_deep"])
    add_cone(f"{prefix}_sh2", (x + 0.14, 0.56, z - 0.11), 0.18, 0.08, 0.32, 12, mats["boxwood_olive"])
    add_cone(f"{prefix}_sh3", (x - 0.13, 0.54, z + 0.12), 0.17, 0.08, 0.28, 12, mats["boxwood_deep"])
    add_cone(f"{prefix}_sh4", (x, 0.80, z), 0.16, 0.04, 0.24, 12, mats["boxwood_olive"])


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "--original" in sys.argv:
        mats = make_materials(make_textures())
    else:
        tokens = {
            "limestone": "DressedLimestone",
            "copper": "PatinatedCopper",
            "granite": "WeatheredGranite",
            "brass": "AgedBrushedBrass",
            "verdigris": "VerdigrisCopper",
            "cup_well": "RecessedCupWell",
            "concrete": "RooftopConcrete",
            "turf": "EmeraldPuttingTurf",
            "iron": "DarkWroughtIron",
            "pennant": "PennantCrimson",
            "tungsten": "WarmTungstenGlass",
            "cedar": "AgedCedarTimber",
            "terracotta": "KilnTerracotta",
            "boxwood_deep": "BoxwoodDeep",
            "boxwood_olive": "BoxwoodOlive",
            "dark_cedar": "OiledDarkCedar",
            "sky_glass": "ArchitecturalSkylightGlass",
            "soffit": "AtriumWarmSoffit",
            "tee_mat": "WovenTeeMat",
        }
        mats = {key: bpy.data.materials.new(token) for key, token in tokens.items()}

    # 1. Deck slab, limestone coping & putting turf
    add_box("deck_slab", (0.0, -0.40, 0.0), (8.80, 0.62, 18.20), mats["concrete"], bevel=0.04)
    add_box("deck_coping", (0.0, -0.068, 0.0), (8.00, 0.084, 17.40), mats["limestone"], bevel=0.02)
    add_box("fairway_turf", (0.0, -0.02, 0.0), (7.28, 0.04, 16.88), mats["turf"])

    # 2. Outer perimeter walls
    add_wall("perim_0", -3.6, 8.4, 3.6, 8.4, 0.38, mats["limestone"], mats["cedar"], mats["granite"])
    add_wall("perim_1", 3.6, 8.4, 3.6, -8.4, 0.38, mats["limestone"], mats["cedar"], mats["granite"])
    add_wall("perim_2", 3.6, -8.4, -3.6, -8.4, 0.38, mats["limestone"], mats["cedar"], mats["granite"])
    add_wall("perim_3", -3.6, -8.4, -3.6, 8.4, 0.38, mats["limestone"], mats["cedar"], mats["granite"])

    # 3. Angled bank walls & corner wedges
    add_wall("back_chevron", -3.6, -4.6, -0.6, -8.4, 0.62, mats["limestone"], mats["copper"], mats["granite"], width=0.26)
    add_prism_xz("back_wedge", [(-3.55, -8.35), (-3.55, -4.75), (-0.75, -8.35)], -0.04, 0.52, mats["granite"])
    add_wall("cup_chamfer", 2.4, -8.4, 3.6, -7.2, 0.40, mats["limestone"], mats["brass"], mats["granite"], width=0.22)

    add_wall("chevron_8", 3.6, 0.6, 1.9, -1.5, 0.68, mats["limestone"], mats["copper"], mats["granite"], width=0.26)
    add_wall("chevron_9", 1.9, -1.5, 3.6, -3.6, 0.68, mats["limestone"], mats["copper"], mats["granite"], width=0.26)
    add_prism_xz("chevron_bastion", [(3.56, 0.45), (2.02, -1.50), (3.56, -3.45)], -0.04, 0.58, mats["granite"])
    add_prism_xz("chevron_top_cap", [(3.58, 0.48), (2.00, -1.50), (3.58, -3.48)], 0.57, 0.64, mats["verdigris"])
    add_box("chev_fin", (2.92, 0.86, -1.50), (0.48, 0.44, 0.58), mats["copper"], bevel=0.025)
    add_box("chev_fin_cap", (2.92, 1.12, -1.50), (0.56, 0.09, 0.66), mats["brass"], bevel=0.015)

    # 4. Central recessed pitched-glass skylight (x in [-2.4, 0.3], z in [-2.2, 2.2])
    add_wall("sky_curb_4", -2.4, -2.2, 0.3, -2.2, 0.46, mats["limestone"], mats["copper"], mats["granite"])
    add_wall("sky_curb_5", 0.3, -2.2, 0.3, 2.2, 0.46, mats["limestone"], mats["copper"], mats["granite"])
    add_wall("sky_curb_6", 0.3, 2.2, -2.4, 2.2, 0.46, mats["limestone"], mats["copper"], mats["granite"])
    add_wall("sky_curb_7", -2.4, 2.2, -2.4, -2.2, 0.46, mats["limestone"], mats["copper"], mats["granite"])

    add_box("sky_well_floor", (-1.05, 0.10, 0.0), (2.46, 0.26, 4.16), mats["granite"])
    add_box("sky_well_glow", (-1.05, 0.24, 0.0), (1.90, 0.04, 3.60), mats["soffit"])

    for idx, (gy, gw, gh) in enumerate([(0.56, 2.44, 0.28), (0.82, 1.68, 0.26), (1.06, 0.90, 0.24)]):
        add_box(f"sky_gable_{idx}_n", (-1.05, gy, -2.07), (gw, gh, 0.064), mats["iron"])
        add_box(f"sky_gable_{idx}_s", (-1.05, gy, 2.07), (gw, gh, 0.064), mats["iron"])

    add_box("sky_ridge", (-1.05, 1.25, 0.0), (0.14, 0.14, 4.34), mats["iron"], bevel=0.015)
    add_box("sky_crest", (-1.05, 1.35, 0.0), (0.06, 0.10, 4.38), mats["verdigris"], bevel=0.01)

    pitch = 2.0 * math.asin(0.281)
    add_box("sky_glass_e", (-0.41, 0.83, 0.0), (1.52, 0.04, 4.18), mats["sky_glass"], rot_z=-pitch)
    add_box("sky_glass_w", (-1.69, 0.83, 0.0), (1.52, 0.04, 4.18), mats["sky_glass"], rot_z=pitch)
    add_box("sky_purlin_e", (-0.41, 0.855, 0.0), (0.06, 0.06, 4.24), mats["iron"], rot_z=-pitch)
    add_box("sky_purlin_w", (-1.69, 0.855, 0.0), (0.06, 0.06, 4.24), mats["iron"], rot_z=pitch)
    for i, rz in enumerate([-2.05, -1.23, -0.41, 0.41, 1.23, 2.05]):
        add_box(f"sky_rafter_{i}_e", (-0.41, 0.858, rz), (1.60, 0.076, 0.076), mats["iron"], rot_z=-pitch)
        add_box(f"sky_rafter_{i}_w", (-1.69, 0.858, rz), (1.60, 0.076, 0.076), mats["iron"], rot_z=pitch)

    # 5. Vent bollard bumper at (1.9, 3.4)
    bx, bz = 1.9, 3.4
    add_cone("vent_bollard_base", (bx, -0.04, bz), 0.385, 0.375, 0.16, 20, mats["granite"])
    add_cone("vent_bollard_body", (bx, 0.10, bz), 0.355, 0.355, 0.62, 20, mats["copper"])
    add_cone("vent_bollard_band1", (bx, 0.15, bz), 0.377, 0.377, 0.075, 20, mats["brass"])
    add_cone("vent_bollard_band2", (bx, 0.64, bz), 0.370, 0.370, 0.070, 20, mats["brass"])
    add_cone("vent_bollard_cap", (bx, 0.70, bz), 0.347, 0.140, 0.16, 20, mats["verdigris"])
    add_cone("vent_bollard_knob", (bx, 0.84, bz), 0.129, 0.055, 0.10, 14, mats["brass"])

    # 6. Tee, cup & flagstick
    tx, tz = -1.6, 6.4
    add_box("tee_frame", (tx, -0.005, tz), (1.28, 0.018, 0.74), mats["dark_cedar"], bevel=0.004)
    add_box("tee_mat", (tx, -0.002, tz), (1.18, 0.024, 0.64), mats["tee_mat"], bevel=0.004)
    for side, mx in (("l", tx - 0.48), ("r", tx + 0.48)):
        add_cone(f"tee_mk_{side}", (mx, -0.01, tz), 0.055, 0.042, 0.072, 14, mats["brass"])
        add_cone(f"tee_mk_cap_{side}", (mx, 0.056, tz), 0.045, 0.012, 0.022, 14, mats["copper"])

    cx, cz = 1.8, -6.4
    add_cone("cup_rim", (cx, -0.022, cz), 0.285, 0.285, 0.030, 24, mats["brass"])
    add_cone("cup_well", (cx, -0.020, cz), 0.232, 0.232, 0.033, 24, mats["cup_well"])

    fx, fz = 1.8, -6.74
    add_cone("flag_base", (fx, -0.02, fz), 0.072, 0.052, 0.085, 14, mats["iron"])
    add_cone("flag_collar", (fx, 0.055, fz), 0.046, 0.046, 0.045, 14, mats["brass"])
    add_cone("flag_pole", (fx, 0.04, fz), 0.020, 0.018, 1.92, 12, mats["brass"])
    add_cone("flag_finial", (fx, 1.93, fz), 0.042, 0.008, 0.075, 12, mats["copper"])
    add_box("flag_trim", (fx + 0.02, 1.72, fz), (0.05, 0.31, 0.028), mats["brass"])
    add_box("flag_pennant", (fx + 0.27, 1.72, fz), (0.54, 0.30, 0.022), mats["pennant"], bevel=0.004)

    # 7. Corner lanterns & terracotta planters
    add_lantern("lantern_tee", -3.95, 8.45, 1.10, mats)
    add_lantern("lantern_mid", 4.05, 1.40, 1.00, mats)
    add_lantern("lantern_cup", 3.95, -8.45, 1.20, mats)

    for idx, (px, pz) in enumerate([(-2.8, -6.9), (4.05, 5.8), (4.05, -5.8), (-4.05, 6.2)]):
        add_planter(f"planter_{idx}", px, pz, mats)

    # 8. Wrought-iron guardrails along north & west deck edges
    add_box("rail_north_bot", (0.0, 0.08, -8.60), (8.24, 0.032, 0.036), mats["iron"])
    add_box("rail_north_mid", (0.0, 0.455, -8.60), (8.24, 0.032, 0.036), mats["iron"])
    add_box("rail_north_top", (0.0, 0.86, -8.60), (8.32, 0.054, 0.064), mats["iron"], bevel=0.01)
    for i in range(5):
        px = -4.12 + i * 2.06
        add_box(f"rail_north_p{i}", (px, 0.40, -8.60), (0.058, 0.98, 0.058), mats["iron"])

    add_box("rail_west_bot", (-4.12, 0.08, 0.0), (0.036, 0.032, 17.20), mats["iron"])
    add_box("rail_west_mid", (-4.12, 0.455, 0.0), (0.036, 0.032, 17.20), mats["iron"])
    add_box("rail_west_top", (-4.12, 0.86, 0.0), (0.064, 0.054, 17.28), mats["iron"], bevel=0.01)
    for i in range(7):
        pz = -8.60 + i * (17.20 / 6.0)
        add_box(f"rail_west_p{i}", (-4.12, 0.40, pz), (0.058, 0.98, 0.058), mats["iron"])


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
    """A leaded skylight with six crest spears and two enamel wind roses."""
    pitch = 2 * math.asin(.281)
    for side in (-1, 1):
        def pane(u, z, depth):
            return (-1.05 + side * (.64 + u*cos(pitch) + depth*sin(pitch)),
                    z, .83 - u*sin(pitch) + depth*cos(pitch))

        # Split each bay into a lozenge and a pair of smaller jewels.
        for i, z in enumerate((-1.64, -.82, 0, .82, 1.64)):
            corners = [(-.58, 0), (0, -.318), (.58, 0), (0, .318)]
            pts = [pane(u, z+v, .042) for u, v in corners]
            for a, b in zip(pts, pts[1:] + pts[:1]):
                s.beam('Gold', a, b, .031, .048)
            for end in (-1, 1):
                p = [pane(u*end, z+v, .021) for u, v in
                     ((.047, 0), (.243, -.128), (.492, 0), (.243, .128))]
                if side*end < 0:
                    p.reverse()
                s.store('Lamp' if i==2 else 'Turquoise', p, [(0, 1, 2, 3)])

        # Glazed compass at either end, over a stepped iron gable.
        z = 2.103*side
        s.rod('Gold', (-1.05, z-.011*side, .813), (-1.05, z+.024*side, .813), .296, 14)
        s.rod('Ink', (-1.05, z+.018*side, .813), (-1.05, z+.045*side, .813), .251, 14)
        for i in range(8):
            a = pi*i/4
            poly = [(-1.05+r*cos(t), z+.046*side, .813+r*sin(t))
                    for r,t in ((.037,a-.50),(.222 if i%2==0 else .155,a),(.037,a+.50))]
            s.store('Ivory',poly,[(0,1,2)])
        s.rod('Lamp',(-1.05,z+.043*side,.813),(-1.05,z+.065*side,.813),.058,8)

    for i,z in enumerate((-2.08,-1.23,-.41,.41,1.23,2.08)):
        top=1.91 if i in (0,5) else 1.68
        s.lathe('Gold',-1.05,z,[(1.355,.071),(1.43,.081),(1.51,.042),(top,.009)],7,False)
        s.lathe('Patina',-1.05,z,[(1.442,.045),(1.531,.096),(1.637,.018)],7,False)
    for u,v in ((2.92,-1.50),(-2.92,-7.42)):
        base=1.159 if u>0 else .491
        s.lathe('Iron',u,v,[(base,.202),(base+.09,.168)],10)
        s.lathe('Lamp',u,v,[(base+.081,.154),(base+.284,.108)],10)
        s.lathe('Patina',u,v,[(base+.265,.202),(base+.40,.044)],10)


def main():
    build()
    if "--original" in sys.argv:
        export_hole_gltf(parse_out_path())
        return
    s.finish(HERE, parse_out_path(), "~census-lark", 16, details)


if __name__ == "__main__":
    main()
