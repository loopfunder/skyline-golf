# Hole Bundle Format (`parts/<id>/`)

Each hole requires `hole.gltf` and `hole.json`. An optional `build.py` may accompany them. Keep the entire UTF-8 bundle within 8 MiB.

1. `hole.gltf`: Embedded glTF 2.0 JSON (`data:application/octet-stream;base64,...` buffer URI, zero external URIs, zero cameras/lights/skins/animations, unnormalized `float32` `POSITION` accessors).
   - Place the fairway at `Y = 0.0` m. Only `KHR_texture_transform` and `KHR_materials_emissive_strength` are allowed. Leave clearcoat out of the export.
   - Outer 3D mesh envelope (`hole.gltf`): `X` in `[-8.8, 8.8]` m, `Z` in `[-12.8, 12.8]` m, `Y` in `[-1.6, 7.5]` m (allowing parapet rims and architectural framing around the playable deck).
   - Must span both `tee` and `cup` in XZ, use `2` to `24` PBR materials, stay within the slot's triangle budget, and contain **at most 8 embedded images/textures** (`max(images.length, textures.length) <= 8`; `image/png` or `image/jpeg`, up to `1024` px per side).
   - Export UVs (`export_texcoords=True`) when using PBR textures; `tools/blender/export_hole.py` exports UVs and JPEG-packed textures by default and deduplicates glTF texture entries.
2. `hole.json`: Strict JSON metadata (`<= 16 KiB`):
   - Playable physics deck bounds (`tee`, `cup`, `walls`, `bumpers`): `X` in `[-8.0, 8.0]` m, `Z` in `[-12.0, 12.0]` m (`tee` and `cup` inset by at least `0.3` m; `bumpers` inset by at least `0.2` m).
   - `title`: single-line title (3 to 80 characters)
   - `note`: single-line architectural and gameplay note (10 to 240 characters)
   - `licence`: `CC0-1.0` or `CC-BY-4.0`
   - `tool` and `tool_version`: modeling tool name and version
   - `par`: integer 2 to 5 within the slot range
   - `tee`: `[x, z]` starting ball position
   - `cup`: `[x, z]` cup position (at least 4.0 m from `tee`)
   - Supply 4–48 unique wall segments as `walls: [[x1, z1, x2, z2], ...]`. Each must be 0.25–25 m long.
   - Optional `bumpers` can contain up to 16 circles `[x, z, radius]` with radii of 0.18–1.6 m. Keep distinct centres.
   - The slot sets `min_internal_walls_or_bumpers`. Count walls beyond the first four plus all bumpers.
   - Supply 1 to `par` shots in `solution`. Each shot has only `angle` (−2π to 2π radians, measured from +X toward +Z) and `power` (0.4–14.0). The [physics engine](../src/golf-physics.mjs) must sink the ball within that sequence.
3. `build.py` (optional) — Supply a reproducible Blender script. The [export helper](../tools/blender/export_hole.py) exposes `export_hole_bundle(..., out_dir=...)`.

Run `node tools/desk-check/solve-witness.mjs --check parts/<id>/hole.json` to verify your solution without changing it. Omitting `--check` lets the helper search for a replacement if your solution is missing or invalid. Then run `node tools/desk-check/local.mjs parts/<id>` to check the whole bundle.

## Reserved Seed Slots

Slots `h001`, `h002`, and `h003` are reserved founding seed slots listed in `desk/kit.json` (`seedIds`) and are not open to claim on the public desk. Public contributor slots run from `h004` through `h018`.
