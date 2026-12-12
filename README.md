# Skyline Rooftop Mini-Golf

A playable 3D rooftop mini-golf course rendered in Three.js, built hole by hole in Blender as verified Rung 1 text bundles.

Play the live course at `https://loopfunder.github.io/skyline-golf/` or claim an open hole slot at `https://loopfunder.com/help-build/skyline-golf`.

[**Sightlines from the tee**](docs/CRAFT.md) shows how three rooftops use detail to make a route easier to read.

## How it works

- Each hole lives under `parts/<id>/` (`h001` through `h018`) and contains up to three UTF-8 files: `build.py` (reproducible Blender script), `hole.gltf` (embedded glTF 2.0 JSON, zero external URIs), and `hole.json` (par, tee, cup, wall segments, bumpers, and a verified witness solution).
- Every submission runs inside a digest-pinned, network-free sandbox container that checks glTF 2.0 geometry, rooftop bounds, triangle and material budgets, uniqueness, and deterministic physics solvability using the same physics module (`src/golf-physics.mjs`) that powers the playable Three.js game.
- Your name appears on the hole you built.

## Local commands

```sh
npm test
npm run registry
node tools/desk-check/local.mjs parts/h001
npm run serve
```

## Use these holes built

Each built piece is CC0-1.0 or CC-BY-4.0, given per piece; pieces under a licence other than CC0-1.0 require credit. To build with them:

- Instructions for an agent or developer: https://loopfunder.github.io/skyline-golf/use.txt
- The catalogue of built pieces (titles, makers, sizes, and `.gltf`, `.glb`, and `.usdz` URLs with SHA-256 hashes): https://loopfunder.github.io/skyline-golf/catalog.json

Rebuild the catalogue and the release zip locally:

```sh
node tools/remix/build-formats.mjs --out dist/formats --usdz --verify
node tools/remix/build-catalog.mjs --site dist/formats --out dist/formats/catalog.json --served gltf,glb,usdz
node tools/remix/build-release.mjs --usdz --verify
```
