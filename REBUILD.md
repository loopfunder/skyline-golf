# Rebuild Skyline Rooftop Mini-Golf in Blender

Extract the whole ZIP and work from its top folder. Use Blender 5.3.0 for the examples. Review Python source before running it. The commands use local files and write previews to separate paths. Choose an unused output name if you have run a command before.

Hole scripts load their original hole.json for the course layout. Keep each hole together with its metadata. The shared course studio and material library are in tools/blender.

## Build h009

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --threads 2 \
  --python-exit-code 1 -P parts/h009/build.py -- --out h009-preview.gltf
```

The [source inventory](tools/blender-sources.json) lists the shared inputs. Keep the original metadata and the maker credits in CREDITS.txt and catalog.json. Preserve the licence and identify your changes when sharing a modified model.
