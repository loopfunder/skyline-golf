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

test('fitting the terrace keeps rails, benches and planters outside long or wide holes', async () => {
  const { buildScenery } = await import('../src/scenery.js');
  const { parseEmbeddedGltf } = await import('../src/gltf-loader.js');
  const { readFileSync } = await import('node:fs');
  const scene = buildScenery();
  const draws = scene.children.length;
  const atRest = new T.Box3().setFromObject(scene);
  for (const id of ['h005', 'h013', 'h014', 'maximum']) {
    const bounds = id === 'maximum'
      ? new T.Box3(new T.Vector3(-8.8, -1.6, -12.8), new T.Vector3(8.8, 7.5, 12.8))
      : new T.Box3().setFromObject(parseEmbeddedGltf(
        readFileSync(new URL('../parts/' + id + '/hole.gltf', import.meta.url), 'utf8'),
      ));
    scene.userData.fitBounds(bounds);
    scene.updateMatrixWorld(true);
    for (const mesh of scene.children) {
      if (!mesh.isInstancedMesh) continue;
      for (let i = 0; i < mesh.count; i++) {
        const matrix = new T.Matrix4();
        mesh.getMatrixAt(i, matrix);
        const box = new T.Box3().setFromBufferAttribute(mesh.geometry.attributes.position)
          .applyMatrix4(matrix.premultiply(mesh.matrixWorld));
        if (box.max.y < -.2) continue;
        assert.ok(box.max.z < bounds.min.z || box.min.z > bounds.max.z ||
          box.max.x < bounds.min.x || box.min.x > bounds.max.x,
          id + ' has a terrace fixture in the model footprint');
      }
    }
    assert.equal(scene.children.length, draws);
    assert.equal(scene.scale.y, 1);
  }
  scene.userData.fitBounds(new T.Box3(new T.Vector3(-4, 0, -7), new T.Vector3(5, 2, 6)));
  assert.ok(atRest.equals(new T.Box3().setFromObject(scene)), 'return to a short hole without compounding scale');
});

test('the first putt and tee number remain visible in the follow camera', async () => {
  const { buildScenery } = await import('../src/scenery.js');
  const { parseEmbeddedGltf } = await import('../src/gltf-loader.js');
  const { readFileSync } = await import('node:fs');
  const scene = buildScenery();
  for (const id of ['h005', 'h013', 'h014']) {
    const read = name => readFileSync(new URL('../parts/' + id + '/' + name, import.meta.url), 'utf8');
    const { tee, cup } = JSON.parse(read('hole.json'));
    const bounds = new T.Box3().setFromObject(parseEmbeddedGltf(read('hole.gltf')));
    scene.userData.fitBounds(bounds);
    scene.updateMatrixWorld(true);
    const dir = new T.Vector3(tee[0] - cup[0], 0, tee[1] - cup[1]).normalize();
    const eye = new T.Vector3(tee[0], 4.68, tee[1]).addScaledVector(dir, 7.65);
    const [u, v] = id === 'h013' ? [1.051, .1] : [0, .71];
    for (const [x, h, dz] of [[0, .11, 0], [u - .16, .01, v], [u, .01, v], [u + .16, .01, v]]) {
      const target = new T.Vector3(tee[0] + x, h, tee[1] + dz);
      const ray = new T.Raycaster(eye, target.clone().sub(eye).normalize(), .1, eye.distanceTo(target));
      assert.equal(ray.intersectObject(scene, true).length, 0, id + ' scenery eclipses the tee');
    }
  }
});
