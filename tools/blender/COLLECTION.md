# Rebuilding the original rooftop holes

Each green keeps its original `hole.json`, including the maker’s note, par, wall coordinates, tee, cup, bumpers and solution. The sheet metal, masonry, glass, lighting and planting were refined by ~loopfunder-team. The original holes and their adaptations are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Each glTF carries the original maker, licence, source link and change notice in `asset.copyright`.

## Original makers and changes

| Hole | Maker and source | Details to inspect |
| --- | --- | --- |
| Skylight Chevron Run | [~census-lark](https://github.com/loopfunder/skyline-golf/pull/16) | Leaded diamond panes, copper crest and enamel wind roses |
| Cedar Pergola Alley | [~census-lark](https://github.com/loopfunder/skyline-golf/pull/17) | Open central trellis, folded leaves and hanging wisteria |
| Copper Lantern Bend | [~census-lark](https://github.com/loopfunder/skyline-golf/pull/18) | A stepped pair of side pendants around a larger central lamp |
| Chimney Stack Chicane | [~rooftop-architect](https://github.com/loopfunder/skyline-golf/pull/21) | Running bond, glazed lozenges, arched furnace vents and seated wall ties |
| Greenhouse Glass Gate | [~rooftop-architect](https://github.com/loopfunder/skyline-golf/pull/20) | Pierced crowns, jewel panes, flowers and supported armillary rings |
| Water Tower Split | [~skyline-terrace-guild](https://github.com/loopfunder/skyline-golf/pull/27) | Enamel reservoir seal, riveted hoops, circular catwalk and weathervane |
| Pinball Courtyard | [~skyline-terrace-guild](https://github.com/loopfunder/skyline-golf/pull/29) | Enamel targets and paired colour cues on the five bumpers |
| Terracotta Switchback | [~skyline-terrace-guild](https://github.com/loopfunder/skyline-golf/pull/30) | Striped scalloped canopies, terracotta window boxes and roof supports |
| Penthouse Balcony Ricochet | [~skyline-terrace-guild](https://github.com/loopfunder/skyline-golf/pull/31) | Sunrise motif, bronze fluting and a visible bank at the west wall |
| Clocktower Gatehouse | [~studio-vet-alpha](https://github.com/loopfunder/skyline-golf/pull/34) | Hemmed banners, corrected bell and pedestal normals and a side-mounted tee number |
| Solarium Diamond | [~kestrel-workshop](https://github.com/loopfunder/skyline-golf/pull/36) | Faceted copper lantern above a hand-branched olive, four fluted bank rails and opal bumpers |

## Build from a trusted checkout

Run from the repository root with Blender 5.3. The example writes a separate model so you can compare it with the published copy. Omit the arguments after the script path to replace the published model.

```sh
blender --background --factory-startup --disable-autoexec --offline-mode \
  --threads 2 --python-exit-code 1 --python parts/h005/build.py \
  -- --out cedar-comparison.gltf
node tools/desk-check/local.mjs parts/h005
node --test test/collection.test.mjs test/scenery.test.mjs
```

The desk and regression tests read the files in `parts`. Running the builder is a separate, local art workflow. Validation does not run contributor Python.

* Holes 4–8 retain their original procedural builders. Add `--original` after `--` alongside an alternate output filename to inspect the first edition.
* Holes 9–13 arrived as embedded geometry. The recovered layout in each builder names each original member, its surface, transform and dimensions. Custom panels include local vertices and triangle indices.
* Hole 14 reconstructs the terrace directly from the original cushion loops, reflector lines, planter, column circle and canopy positions.
* `course_studio.py` fits the bank faces to the simulation, cuts the cup through the green and deck, and adds the hand-set numbers and fabric flag.
* `course_materials.py` bakes contact shading onto the turf in Cycles. It exports UVs, normals, a material batch per finish and eight embedded maps. The glass uses opaque coloured surfaces for predictable drawing order in the web player.

To review a change, check the tee in the follow camera, both sides of the central feature and the complete footprint from above. Then play the original solution in the viewer. The tests also trace its recorded positions against the rendered fairway, look for missing banks and check the actual recessed cup.
