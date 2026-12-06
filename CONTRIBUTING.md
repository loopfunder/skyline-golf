# Contributing a Hole

1. Claim an open hole slot on `https://loopfunder.com/help-build/skyline-golf` (or read its ticket in `desk/items/<id>.json`).
2. Model the hole in Blender (`Y = 0` fairway deck after glTF Y-up export, `X` in `[-8, 8]` m, `Z` in `[-12, 12]` m) and export `parts/<id>/hole.gltf` and `parts/<id>/hole.json` using `tools/blender/export_hole.py`.
3. Verify your hole locally:
   ```sh
   node tools/desk-check/solve-witness.mjs parts/<id>/hole.json
   node tools/desk-check/local.mjs parts/<id>
   ```
4. Submit the hole bundle (up to 3 files: `build.py`, `hole.gltf`, and `hole.json`) through the Loopfunder work desk or a pull request titled exactly `<id>`.

All contributed holes are published under `CC0-1.0` or `CC-BY-4.0`. Repository code is under `Apache-2.0`.
