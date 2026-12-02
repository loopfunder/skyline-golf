"""Generate the 3 founding Blender rooftop mini-golf holes (h001, h002, h003) for Skyline Mini-Golf.

Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b --python tools/blender/build_seeds.py
"""
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_hole import clear_scene, export_hole_bundle, make_pbr_material


def gltf_to_blender(x: float, y: float, z: float) -> Vector:
    # export_yup=True maps Blender (bx, by, bz) -> glTF (bx, bz, -by)
    return Vector((x, -z, y))


def add_box(name: str, center_gltf, size_gltf, mat, rot_y: float = 0.0, bevel: float = 0.0):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size_gltf
    bmesh.ops.scale(bm, vec=(sx, sz, sy), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = gltf_to_blender(*center_gltf)
    obj.rotation_euler = (0.0, 0.0, -rot_y)
    obj.data.materials.append(mat)
    return obj


def add_cylinder(name: str, base_gltf, radius: float, height: float, segments: int, mat):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=height,
    )
    bmesh.ops.translate(bm, vec=(0.0, 0.0, height * 0.5), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = gltf_to_blender(*base_gltf)
    obj.data.materials.append(mat)
    return obj


def add_wall_segment(name: str, seg, height: float, thickness: float, mat_wall, mat_cap):
    x1, z1, x2, z2 = seg
    mx = (x1 + x2) * 0.5
    mz = (z1 + z2) * 0.5
    dx = x2 - x1
    dz = z2 - z1
    length = math.hypot(dx, dz) + thickness * 0.65
    # In glTF, angle in XZ plane around Y:
    angle = math.atan2(dz, dx)
    add_box(f"{name}_body", (mx, height * 0.5, mz), (length, height, thickness), mat_wall, rot_y=angle, bevel=0.025)
    add_box(f"{name}_cap", (mx, height + 0.03, mz), (length + 0.04, 0.06, thickness + 0.05), mat_cap, rot_y=angle, bevel=0.012)


def add_fairway_plinth(x_min, x_max, z_min, z_max, mats):
    cx = (x_min + x_max) * 0.5
    cz = (z_min + z_max) * 0.5
    w = x_max - x_min
    d = z_max - z_min
    # Concrete rooftop deck slab below
    add_box("deck_slab", (cx, -0.36, cz), (w + 0.9, 0.50, d + 0.9), mats["concrete"], bevel=0.05)
    # Stone trim border cleanly below turf top surface (zero coplanar z-fighting)
    add_box("deck_trim", (cx, -0.075, cz), (w + 0.35, 0.08, d + 0.35), mats["limestone"], bevel=0.02)
    # Striped putting turf panels cleanly at Y = 0.000
    n_stripes = max(6, int(round(d / 1.4)))
    stripe_d = d / n_stripes
    for i in range(n_stripes):
        sz = z_min + (i + 0.5) * stripe_d
        m = mats["turf_a"] if i % 2 == 0 else mats["turf_b"]
        add_box(f"turf_{i}", (cx, -0.016, sz), (w, 0.032, stripe_d - 0.004), m)


def add_tee_and_cup(tee, cup, mats):
    # Tee mat & rubber markers
    add_box("tee_mat", (tee[0], 0.008, tee[1]), (1.15, 0.016, 0.62), mats["tee_mat"], bevel=0.006)
    add_cylinder("tee_marker_l", (tee[0] - 0.48, 0.01, tee[1]), 0.055, 0.06, 14, mats["brass"])
    add_cylinder("tee_marker_r", (tee[0] + 0.48, 0.01, tee[1]), 0.055, 0.06, 14, mats["brass"])

    # Cup ring & recessed dark well + brass rim + corner flagstick (offset slightly behind cup so ball plays clean)
    add_cylinder("cup_rim", (cup[0], -0.005, cup[1]), 0.28, 0.024, 24, mats["brass"])
    add_cylinder("cup_well", (cup[0], -0.002, cup[1]), 0.23, 0.026, 24, mats["cup_dark"])
    # Flagpole stands cleanly behind the cup rim on the back edge
    fx, fz = cup[0], cup[1] - 0.36
    add_cylinder("flag_base", (fx, 0.0, fz), 0.06, 0.08, 12, mats["brass"])
    add_cylinder("flag_pole", (fx, 0.0, fz), 0.022, 1.85, 10, mats["brass"])
    add_box("flag_pennant", (fx + 0.26, 1.66, fz), (0.50, 0.28, 0.022), mats["flag_red"], bevel=0.005)


def add_planter(name, x, z, mats):
    add_box(f"{name}_box", (x, 0.26, z), (0.72, 0.52, 0.72), mats["terracotta"], bevel=0.03)
    add_box(f"{name}_soil", (x, 0.50, z), (0.58, 0.06, 0.58), mats["cedar"])
    add_cylinder(f"{name}_bush1", (x, 0.52, z), 0.26, 0.38, 12, mats["foliage"])
    add_cylinder(f"{name}_bush2", (x + 0.14, 0.52, z - 0.10), 0.18, 0.28, 10, mats["turf_a"])


def add_lantern(name, x, z, mats):
    add_cylinder(f"{name}_post", (x, 0.0, z), 0.055, 1.65, 10, mats["iron"])
    add_box(f"{name}_cap", (x, 1.86, z), (0.34, 0.08, 0.34), mats["iron"], bevel=0.02)
    add_box(f"{name}_glow", (x, 1.72, z), (0.20, 0.24, 0.20), mats["lantern_glow"])


def make_palette():
    return {
        "turf_a": make_pbr_material("TurfLight", (0.14, 0.44, 0.22), 0.0, 0.88),
        "turf_b": make_pbr_material("TurfDeep", (0.11, 0.37, 0.18), 0.0, 0.90),
        "cedar": make_pbr_material("CedarTimber", (0.48, 0.26, 0.13), 0.0, 0.72),
        "brass": make_pbr_material("BrushedBrass", (0.82, 0.64, 0.26), 0.85, 0.28),
        "limestone": make_pbr_material("Limestone", (0.78, 0.75, 0.68), 0.0, 0.82),
        "concrete": make_pbr_material("RooftopConcrete", (0.38, 0.40, 0.43), 0.0, 0.92),
        "terracotta": make_pbr_material("TerracottaBrick", (0.64, 0.25, 0.16), 0.0, 0.78),
        "iron": make_pbr_material("WroughtIron", (0.14, 0.16, 0.19), 0.75, 0.42),
        "tee_mat": make_pbr_material("TeeMat", (0.08, 0.25, 0.15), 0.0, 0.94),
        "cup_dark": make_pbr_material("CupWell", (0.03, 0.03, 0.04), 0.0, 0.95),
        "flag_red": make_pbr_material("FlagPennant", (0.86, 0.19, 0.14), 0.0, 0.55),
        "foliage": make_pbr_material("Boxwood", (0.12, 0.32, 0.14), 0.0, 0.86),
        "lantern_glow": make_pbr_material("LanternGlass", (1.0, 0.84, 0.52), 0.0, 0.2, emission_color=(1.0, 0.82, 0.46), emission_strength=2.2),
    }


def build_h001():
    clear_scene()
    mats = make_palette()
    # Fairway: X in [-2.6, 2.6], Z in [-7.5, 7.5]
    tee = [0.0, 5.8]
    cup = [0.0, -5.6]
    walls = [
        [-2.6, -7.5, 2.6, -7.5],
        [2.6, -7.5, 2.6, 7.5],
        [2.6, 7.5, -2.6, 7.5],
        [-2.6, 7.5, -2.6, -7.5],
        # Angled back corners for clean ricochet lines
        [-2.6, -5.8, -1.2, -7.5],
        [2.6, -5.8, 1.2, -7.5],
    ]
    bumpers = [
        [0.0, 0.4, 0.48],  # Central copper rebound post
    ]
    add_fairway_plinth(-2.6, 2.6, -7.5, 7.5, mats)
    for i, seg in enumerate(walls):
        add_wall_segment(f"wall_{i}", seg, 0.32, 0.22, mats["cedar"], mats["brass"])
    # Central copper bollard + cap
    add_cylinder("center_post", (0.0, 0.0, 0.4), 0.48, 0.68, 24, mats["terracotta"])
    add_cylinder("center_post_ring", (0.0, 0.64, 0.4), 0.52, 0.09, 24, mats["brass"])
    add_tee_and_cup(tee, cup, mats)

    # Rooftop planters & corner lanterns outside rails
    for i, (px, pz) in enumerate([(-3.2, -5.5), (3.2, -5.5), (-3.2, 0.4), (3.2, 0.4), (-3.2, 5.8), (3.2, 5.8)]):
        add_planter(f"planter_{i}", px, pz, mats)
    add_lantern("lantern_l", -3.1, -7.3, mats)
    add_lantern("lantern_r", 3.1, -7.3, mats)

    # Verified witness solution: gentle bank off right rail around the center post straight to cup (2 strokes)
    # Exact angles/powers will be refined by solve_witnesses.mjs right after export!
    solution = [
        {"angle": -1.32, "power": 6.4},
        {"angle": -1.78, "power": 4.2},
    ]
    export_hole_bundle(
        slot_id="h001",
        title="Terrace Straightaway",
        note="Cedar-trimmed rooftop straightaway with a central copper rebound bollard, angled backboards, and parapet planters.",
        par=2,
        tee=tee,
        cup=cup,
        walls=walls,
        bumpers=bumpers,
        solution=solution,
    )


def build_h002():
    clear_scene()
    mats = make_palette()
    # Right-hand dogleg: tee at (-2.4, 6.2), cup at (3.2, -5.4)
    tee = [-2.4, 6.2]
    cup = [3.2, -5.4]
    walls = [
        [-4.4, 8.0, 0.2, 8.0],
        [0.2, 8.0, 0.2, -1.2],
        [0.2, -1.2, 5.4, -1.2],
        [5.4, -1.2, 5.4, -7.8],
        [5.4, -7.8, -4.4, -7.8],
        [-4.4, -7.8, -4.4, 8.0],
        # Chamfered 45-deg bank wall at top-left elbow
        [-4.4, -4.8, -1.6, -7.8],
        # Internal brick baffle guarding straight line
        [-1.0, -3.6, 1.8, -3.6],
    ]
    bumpers = [
        [2.6, -6.3, 0.42],
    ]
    add_fairway_plinth(-4.4, 5.4, -7.8, 8.0, mats)
    for i, seg in enumerate(walls):
        add_wall_segment(f"wall_{i}", seg, 0.34, 0.24, mats["terracotta"], mats["limestone"])
    add_cylinder("bumper_0", (2.6, 0.0, -6.3), 0.42, 0.56, 20, mats["brass"])
    add_tee_and_cup(tee, cup, mats)

    # Brick archway spanning the elbow entrance at Z = -1.2, X in [-4.4, 0.2]
    add_box("arch_pier_l", (-4.4, 1.45, -1.2), (0.62, 2.9, 0.62), mats["terracotta"], bevel=0.03)
    add_box("arch_pier_r", (0.2, 1.45, -1.2), (0.62, 2.9, 0.62), mats["terracotta"], bevel=0.03)
    add_box("arch_lintel", (-2.1, 3.05, -1.2), (5.5, 0.46, 0.72), mats["limestone"], bevel=0.04)
    add_box("arch_crown", (-2.1, 3.38, -1.2), (5.8, 0.20, 0.84), mats["terracotta"], bevel=0.02)
    # Decorative brick colonnade along the far edge
    for i, x in enumerate([-3.2, -1.0, 1.2, 3.4, 5.0]):
        add_box(f"col_{i}", (x, 0.85, -8.35), (0.42, 1.7, 0.42), mats["limestone"], bevel=0.02)
    add_box("col_beam", (0.9, 1.78, -8.35), (9.2, 0.26, 0.54), mats["cedar"], bevel=0.02)
    add_planter("p_elbow", 2.8, 2.5, mats)
    add_planter("p_front", 2.8, 5.5, mats)
    add_lantern("l_1", -4.8, 7.6, mats)
    add_lantern("l_2", 5.8, -7.4, mats)

    solution = [
        {"angle": -1.57, "power": 8.0},
        {"angle": 0.0, "power": 5.0},
    ]
    export_hole_bundle(
        slot_id="h002",
        title="Brick Arch Dogleg",
        note="Terracotta rooftop dogleg passing beneath a masonry archway with a 45-degree limestone bank wall and brass corner bollard.",
        par=3,
        tee=tee,
        cup=cup,
        walls=walls,
        bumpers=bumpers,
        solution=solution,
    )


def build_h003():
    clear_scene()
    mats = make_palette()
    # Wide split fairway with twin octagonal limestone pillars and angled side wings
    tee = [0.0, 7.8]
    cup = [0.0, -7.2]
    walls = [
        [-4.6, -9.2, 4.6, -9.2],
        [4.6, -9.2, 4.6, 9.4],
        [4.6, 9.4, -4.6, 9.4],
        [-4.6, 9.4, -4.6, -9.2],
        # Angled funnel wings guiding side bank shots toward the cup
        [-4.6, -4.8, -2.0, -9.2],
        [4.6, -4.8, 2.0, -9.2],
        # Center chevron splitter near mid-fairway
        [-1.3, 1.6, 0.0, 3.0],
        [0.0, 3.0, 1.3, 1.6],
    ]
    bumpers = [
        [-1.85, -2.4, 0.62],
        [1.85, -2.4, 0.62],
        [0.0, -4.6, 0.42],
    ]
    add_fairway_plinth(-4.6, 4.6, -9.2, 9.4, mats)
    for i, seg in enumerate(walls):
        add_wall_segment(f"wall_{i}", seg, 0.36, 0.24, mats["limestone"], mats["brass"])

    # Twin octagonal limestone pillars + copper domes
    for idx, (bx, bz, br) in enumerate(bumpers):
        h = 2.4 if idx < 2 else 0.72
        segs = 8 if idx < 2 else 20
        add_cylinder(f"pillar_base_{idx}", (bx, 0.0, bz), br, h, segs, mats["limestone"] if idx < 2 else mats["terracotta"])
        add_cylinder(f"pillar_cap_{idx}", (bx, h, bz), br * 1.08, 0.14, segs, mats["brass"])
        if idx < 2:
            add_cylinder(f"pillar_finial_{idx}", (bx, h + 0.14, bz), br * 0.52, 0.42, 12, mats["terracotta"])

    # Overhead cedar pergola frames near the tee
    for idx, pz in enumerate([4.8, 6.4, 8.0]):
        add_box(f"perg_l_{idx}", (-4.9, 1.5, pz), (0.28, 3.0, 0.28), mats["cedar"], bevel=0.02)
        add_box(f"perg_r_{idx}", (4.9, 1.5, pz), (0.28, 3.0, 0.28), mats["cedar"], bevel=0.02)
        add_box(f"perg_top_{idx}", (0.0, 3.08, pz), (10.3, 0.24, 0.30), mats["cedar"], bevel=0.02)

    add_tee_and_cup(tee, cup, mats)
    for idx, (px, pz) in enumerate([(-5.2, -7.2), (5.2, -7.2), (-5.2, 0.0), (5.2, 0.0)]):
        add_planter(f"planter_{idx}", px, pz, mats)
    add_lantern("l_fl", -5.0, -9.0, mats)
    add_lantern("l_fr", 5.0, -9.0, mats)

    solution = [
        {"angle": -1.25, "power": 7.5},
        {"angle": -1.8, "power": 6.0},
    ]
    export_hole_bundle(
        slot_id="h003",
        title="Twin Pillar Bank Shot",
        note="Wide limestone rooftop fairway split by a cedar chevron and twin octagonal pillars with angled wing backboards.",
        par=3,
        tee=tee,
        cup=cup,
        walls=walls,
        bumpers=bumpers,
        solution=solution,
    )


if __name__ == "__main__":
    build_h001()
    build_h002()
    build_h003()
