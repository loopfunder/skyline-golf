import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../vendor/three.mjs';

test('the perimeter wraps the deck on all four sides without entering the putting lane', async () => {
  const stage = await import('../src/scenery.js').catch((e) => {
    if (e.code !== 'ERR_MODULE_NOT_FOUND') throw e;
  });
  assert.ok(stage?.buildScenery, 'missing environmental geometry');
  const group = stage.buildScenery(5);
  const box = new T.Box3().setFromObject(group);
  assert.ok(box.min.x < -7 && box.max.x > 7 && box.min.z < -9 && box.max.z > 9);
  let draws = 0;
  group.traverse((mesh) => {
    if (!mesh.isMesh) return;
    draws++;
    if (!mesh.isInstancedMesh) return;
    for (let i = 0; i < mesh.count; i++) {
      const m = new T.Matrix4();
      mesh.getMatrixAt(i, m);
      assert.ok(m.determinant() > 0, 'finite, non-degenerate instance');
      const bounds = new T.Box3().setFromBufferAttribute(mesh.geometry.attributes.position).applyMatrix4(m);
      assert.ok(
        bounds.max.y < -0.2 || bounds.min.x > 6 || bounds.max.x < -6 || bounds.min.z > 8 || bounds.max.z < -8,
      );
    }
  });
  assert.ok(draws > 0 && draws <= 18, 'bounded scenery draw calls');
});

test('the lavender is batched and has finite bounds', async () => {
  const { buildScenery } = await import('../src/scenery.js');
  const scene = buildScenery(5);
  const batch = scene.children.find((child) => child.material?.name === 'lavender');
  assert.ok(batch?.isInstancedMesh && batch.count > 6);
  const box = new T.Box3().setFromObject(batch);
  assert.ok(!box.isEmpty() && Number.isFinite(box.min.x + box.max.y + box.min.z));
});
