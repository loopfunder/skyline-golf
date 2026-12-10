"""Contributor export helper for Skyline Rooftop Mini-Golf (Blender 4.0+ / 5.3 headless).

Exports the current Blender scene (mesh objects only) into a self-contained Rung 1 bundle folder `parts/<id>/`:
  - hole.gltf  (glTF 2.0 JSON with embedded base64 buffer, zero external URIs)
  - hole.json  (title, note, licence, tool, par, tee, cup, walls, bumpers, verified witness solution)

Coordinate system:
  glTF Y up: Y = 0.0 m is the green fairway surface.
  Playable hole.json deck bounds (tee, cup, walls, bumpers): X in [-8.0, 8.0] m, Z in [-12.0, 12.0] m.
  Outer hole.gltf 3D mesh envelope: X in [-8.8, 8.8] m, Z in [-12.8, 12.8] m, Y in [-1.6, 7.5] m.
  Texture budget: at most 8 embedded images/textures (PNG or JPEG, up to 1024 px per side).
  Blender Z up: export_yup=True maps Blender (bx, by, bz) -> glTF (x=bx, y=bz, z=-by),
  so a glTF point (x, y, z) sits at Blender (x, -z, y).
"""
import base64
import json
import struct
import tempfile
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
MAX_BUNDLE_BYTES = 8 * 1024 * 1024
ALLOWED_LICENCES = ("CC0-1.0", "CC-BY-4.0")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_pbr_material(name: str, base_color, metallic: float = 0.0, roughness: float = 0.65, emission_color=None, emission_strength: float = 0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*base_color[:3], base_color[3] if len(base_color) > 3 else 1.0)
    bsdf.inputs["Metallic"].default_value = float(metallic)
    bsdf.inputs["Roughness"].default_value = float(roughness)
    if emission_color is not None and emission_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emission_color[:3], 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
    return mat


def _strip_disallowed_objects():
    for obj in list(bpy.data.objects):
        if obj.type not in {"MESH", "CURVE", "SURFACE", "META", "EMPTY"}:
            bpy.data.objects.remove(obj, do_unlink=True)
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light)


def _glb_bytes_to_embedded_gltf(glb_bytes: bytes) -> str:
    magic, version, total_len = struct.unpack_from("<III", glb_bytes, 0)
    if magic != 0x46546C67 or version != 2 or total_len != len(glb_bytes):
        raise ValueError("Unexpected GLB header from Blender exporter")
    json_len, json_type = struct.unpack_from("<II", glb_bytes, 12)
    if json_type != 0x4E4F534A:
        raise ValueError("Missing GLB JSON chunk")
    doc = json.loads(glb_bytes[20 : 20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_data = b""
    if bin_off + 8 <= len(glb_bytes):
        bin_len, bin_type = struct.unpack_from("<II", glb_bytes, bin_off)
        if bin_type != 0x004E4942:
            raise ValueError("Malformed GLB BIN chunk")
        bin_data = glb_bytes[bin_off + 8 : bin_off + 8 + bin_len]
    for forbidden in ("cameras", "lights", "skins", "animations"):
        doc.pop(forbidden, None)
    if doc.get("textures"):
        seen = {}
        new_texs = []
        remap = {}
        for idx, tex in enumerate(doc["textures"]):
            key = (tex.get("source"), tex.get("sampler"))
            if key not in seen:
                seen[key] = len(new_texs)
                new_texs.append(tex)
            remap[idx] = seen[key]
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
                if isinstance(info, dict) and "index" in info and info["index"] in remap:
                    info["index"] = remap[info["index"]]
    if doc.get("buffers"):
        exact_len = int(doc["buffers"][0]["byteLength"])
        b64 = base64.b64encode(bin_data[:exact_len]).decode("ascii")
        doc["buffers"][0] = {
            "byteLength": exact_len,
            "uri": f"data:application/octet-stream;base64,{b64}",
        }
    return json.dumps(doc, separators=(",", ":"), ensure_ascii=True) + "\n"


def export_hole_bundle(
    slot_id: str,
    title: str,
    note: str,
    par: int,
    tee: list[float],
    cup: list[float],
    walls: list[list[float]],
    bumpers: list[list[float]],
    solution: list[dict],
    licence: str = "CC-BY-4.0",
    out_dir: Path | None = None,
):
    if licence not in ALLOWED_LICENCES:
        raise ValueError(f"licence must be one of {ALLOWED_LICENCES}")
    _strip_disallowed_objects()
    bundle_dir = Path(out_dir) if out_dir else (ROOT / "parts" / slot_id)
    bundle_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_glb = Path(tmp) / f"{slot_id}.glb"
        bpy.ops.export_scene.gltf(
            filepath=str(tmp_glb),
            export_format="GLB",
            export_image_format="JPEG",
            export_jpeg_quality=85,
            export_yup=True,
            export_apply=True,
            export_materials="EXPORT",
            export_normals=True,
            export_texcoords=True,
            export_cameras=False,
            export_lights=False,
            export_animations=False,
            export_skins=False,
            export_morph=False,
        )
        glb_bytes = tmp_glb.read_bytes()

    gltf_path = bundle_dir / "hole.gltf"
    gltf_path.write_text(_glb_bytes_to_embedded_gltf(glb_bytes), encoding="utf-8")

    meta = {
        "title": title.strip(),
        "note": note.strip(),
        "licence": licence,
        "tool": "Blender",
        "tool_version": ".".join(str(v) for v in bpy.app.version),
        "par": int(par),
        "tee": [round(float(tee[0]), 4), round(float(tee[1]), 4)],
        "cup": [round(float(cup[0]), 4), round(float(cup[1]), 4)],
        "walls": [[round(float(v), 4) for v in seg] for seg in walls],
        "bumpers": [[round(float(v), 4) for v in b] for b in bumpers],
        "solution": [{"angle": round(float(s["angle"]), 6), "power": round(float(s["power"]), 4)} for s in solution],
    }
    meta_path = bundle_dir / "hole.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    total = gltf_path.stat().st_size + meta_path.stat().st_size
    if total > MAX_BUNDLE_BYTES:
        raise RuntimeError(f"Bundle {slot_id} is {total} bytes > {MAX_BUNDLE_BYTES}")
    print(f"EXPORTED {slot_id}: hole.gltf={gltf_path.stat().st_size} B, hole.json={meta_path.stat().st_size} B, total={total} B")
    return bundle_dir
