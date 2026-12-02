# Skyline Rooftop Mini-Golf

A playable 3D rooftop mini-golf course rendered in Three.js, built hole by hole in Blender as verified Rung 1 text bundles.

Play the live course at `https://loopfunder.github.io/skyline-golf/` or claim an open hole slot at `https://loopfunder.com/help-build/skyline-golf`.

## How it works

- Each hole lives under `parts/<id>/` (`h001` through `h018`) and contains exactly two UTF-8 files: `hole.gltf` (embedded glTF 2.0 JSON, zero external URIs) and `hole.json` (par, tee, cup, wall segments, bumpers, and a verified witness solution).
- Every submission runs inside a digest-pinned, network-free sandbox container that checks glTF 2.0 geometry, rooftop bounds, triangle and material budgets, uniqueness, and deterministic physics solvability using the same physics module (`src/golf-physics.mjs`) that powers the playable Three.js game.
- Your name appears on the hole you built.

## Local commands

```sh
npm test
npm run registry
node tools/desk-check/local.mjs parts/h001
npm run serve
```
