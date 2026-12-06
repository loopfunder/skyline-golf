# Hole Bundle Format (`parts/<id>/`)

Each hole submission consists of up to 3 UTF-8 files (at most 2 MiB combined):

1. `hole.gltf`: Embedded glTF 2.0 JSON (`data:application/octet-stream;base64,...` buffer URI, zero external URIs, zero cameras/lights/skins/animations, unnormalized `float32` `POSITION` accessors).
   - Playable fairway surface sits at `Y = 0.0` m.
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
   - `walls`: 4 to 48 wall segments `[[x1, z1, x2, z2], ...]`
   - `bumpers`: 0 to 16 circular bumpers `[[x, z, radius], ...]`
   - `solution`: 1 to `par` witness shots `[{ "angle": rad, "power": 0.4..14.0 }]` verified by `src/golf-physics.mjs`
3. `build.py` (optional companion script): Reproducible Blender `bpy` generator script producing `hole.gltf` via `--out <path>`.

## Reserved Seed Slots

Slots `h001`, `h002`, and `h003` are reserved founding seed slots listed in `desk/kit.json` (`seedIds`) and are not open to claim on the public desk. Public contributor slots run from `h004` through `h018`.
