# Security Policy

Submissions are untrusted input and are verified inside a `--network=none`, `--read-only`, `--cap-drop=ALL`, non-root sandbox container pinned by immutable SHA-256 digest in `desk/project.json`.

- External URIs in `hole.gltf` are refused.
- Only `hole.gltf` and `hole.json` inside the claimed `parts/<id>/` directory may be added.
- The static site loads zero external CDN scripts and renders all contributor metadata via `textContent`.
