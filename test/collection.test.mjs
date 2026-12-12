// The restored collection has a playable cup and lives inside the same
// WebGL loader and scoring rules as the rest of the course.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Raycaster, Vector3 } from '../vendor/three.mjs';
import { modelTextureImages, parseEmbeddedGltf } from '../src/gltf-loader.js';
import { CUP_RADIUS, simulateShot, verifySolution } from '../src/golf-physics.mjs';

const makers = [
  '~census-lark', '~census-lark', '~census-lark',
  '~rooftop-architect', '~rooftop-architect',
  '~skyline-terrace-guild', '~skyline-terrace-guild', '~skyline-terrace-guild', '~skyline-terrace-guild',
  '~studio-vet-alpha', '~kestrel-workshop',
];

for (const [index, maker] of makers.entries()) {
  const id = 'h' + String(index + 4).padStart(3, '0');
  const read = name => readFileSync(new URL('../parts/' + id + '/' + name, import.meta.url), 'utf8');

  test(id + ' retains the maker and licence when downloaded separately', () => {
    const { asset } = JSON.parse(read('hole.gltf'));
    const { licence } = JSON.parse(read('hole.json'));
    for (const source of [asset.copyright, read('build.py')]) {
      assert.ok(source?.includes(maker), 'Missing original artist');
      assert.ok(source?.includes(licence), 'Missing licence');
    }
  });

  test(id + ' fits in a draw per material and keeps a real cup at the playable target', () => {
    const hole = JSON.parse(read('hole.json'));
    assert.equal(verifySolution(hole).ok, true);
    const file = read('hole.gltf');
    const { materials, meshes } = JSON.parse(file);
    const group = parseEmbeddedGltf(file);
    assert.ok(modelTextureImages(group).length > 0);
    assert.ok(meshes.reduce((n, mesh) => n + mesh.primitives.length, 0) <= materials.length);
    group.updateMatrixWorld(true);
    const down = new Vector3(0, -1, 0);
    const ground = (x, z, h = 0.12) => {
      const ray = new Raycaster(new Vector3(x, h, z), down);
      return ray.intersectObject(group, true).map(hit => hit.point.y);
    };
    for (const [ax, az, bx, bz] of hole.walls) {
      const length = Math.hypot(ax - bx, az - bz);
      const faces = [-.05, 0, .05].flatMap(offset => ground(
        (ax + bx) / 2 + offset * (bz - az) / length,
        (az + bz) / 2 - offset * (bx - ax) / length, 8,
      ));
      assert.ok(faces.some(y => y > .09), 'Missing bank at ' + [ax, az, bx, bz]);
    }
    let start = hole.tee;
    for (const { angle, power } of hole.solution) {
      const shot = simulateShot(start, angle, power, hole, { recordTrail: true });
      for (const [x, z] of shot.trail) {
        if (Math.hypot(x - hole.cup[0], z - hole.cup[1]) < CUP_RADIUS + .01) continue;
        const atBall = ground(x, z, .50);
        assert.ok(atBall.some(y => Math.abs(y) < .001), 'No level fairway at ' + [x, z]);
        assert.ok(atBall.every(y => y < .012), 'A wall covers the ball at ' + [x, z]);
      }
      start = shot.finalPos;
    }
    assert.ok(ground(...hole.tee).some(h => Math.abs(h) < 0.001), 'Missing level tee');
    for (const angle of [0, Math.PI / 2, Math.PI, 3 * Math.PI / 2]) {
      const radius = CUP_RADIUS * 0.7;
      const [x, z] = hole.cup;
      const atCup = ground(x + Math.cos(angle) * radius, z + Math.sin(angle) * radius);
      assert.ok(atCup.length && Math.max(...atCup) < -0.06, 'Cup must have a recessed floor');
    }
  });
}

test('the gatehouse bollards face out and the short tee leaves room for its number', () => {
  const read = name => readFileSync(new URL('../parts/h013/' + name, import.meta.url), 'utf8');
  const { tee } = JSON.parse(read('hole.json'));
  const group = parseEmbeddedGltf(read('hole.gltf'));
  group.updateMatrixWorld(true);
  for (const x of [-1.2, 1.2]) {
    const front = new Raycaster(new Vector3(x, .21, 2.7), new Vector3(0, 0, -1));
    const hits = front.intersectObject(group, true);
    assert.ok(hits.length && hits[0].point.z > 1.85, 'expected the front face of the limestone plinth');
  }
  const eye = new Vector3(tee[0], 4.68, tee[1] + 7.65);
  for (const x of [.8, 1.3]) {
    for (const offset of [-.06, .25]) {
      const point = new Vector3(tee[0] + x, .012, tee[1] + offset);
      const down = new Raycaster(point, new Vector3(0, -1, 0));
      assert.ok(down.intersectObject(group, true)[0].point.y > .002, 'missing number plate');
      const sight = new Raycaster(eye, point.clone().sub(eye).normalize(), .1, eye.distanceTo(point));
      assert.equal(sight.intersectObject(group, true).length, 0, 'number plate is hidden');
    }
  }
});
