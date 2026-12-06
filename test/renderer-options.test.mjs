import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import * as THREE from '../vendor/three.mjs';
import { createHolePlaceholder } from '../src/game3d.js';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
const pageSources = () => [
  'index.html',
  ...readdirSync(join(ROOT, 'src')).filter((f) => /\.m?js$/.test(f)).map((f) => `src/${f}`),
];

test('the course canvas does not keep its drawing buffer, and nothing reads the canvas back', () => {
  const game = readFileSync(join(ROOT, 'src/game3d.js'), 'utf8');
  assert.doesNotMatch(game, /preserveDrawingBuffer\s*:\s*true/, 'keeping the buffer costs phones a copy every frame');
  for (const rel of pageSources()) {
    let text = readFileSync(join(ROOT, rel), 'utf8');
    if (rel === 'src/app.js') {
      // The one allowed read-back is the scorecard picture: its own 2D canvas, never the course.
      assert.match(text, /const scoreCanvas = document\.createElement\('canvas'\);/);
      assert.match(text, /scoreCanvas\.getContext\('2d'\)/);
      assert.doesNotMatch(text, /scoreCanvas\.getContext\('(webgl2?|experimental-webgl)'\)/);
      text = text.replace(/scoreCanvas\.toDataURL\('image\/png'\)/g, '');
    }
    assert.doesNotMatch(text, /\b(toDataURL|toBlob|readPixels|captureStream)\s*\(/, `${rel} reads the canvas back`);
  }
});

test('a hole that cannot be loaded is stood in for by a green the size of its walls', () => {
  const hole = JSON.parse(readFileSync(join(ROOT, 'test/fixtures/h001/hole.json'), 'utf8'));
  const stand = createHolePlaceholder(hole);
  stand.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(stand);
  const xs = hole.walls.flatMap((w) => [w[0], w[2]]);
  const zs = hole.walls.flatMap((w) => [w[1], w[3]]);
  assert.ok(box.min.x <= Math.min(...xs) && box.max.x >= Math.max(...xs));
  assert.ok(box.min.z <= Math.min(...zs) && box.max.z >= Math.max(...zs));
  assert.ok(box.max.y <= 0.5, 'a flat stand-in, not a block');
  for (const [x, z] of [hole.tee, hole.cup]) {
    assert.ok(x >= box.min.x && x <= box.max.x && z >= box.min.z && z <= box.max.z, 'tee and cup are on it');
  }
  let meshes = 0;
  stand.traverse((o) => { if (o.isMesh) meshes += 1; });
  assert.ok(meshes >= 1 && meshes <= 2);
});
