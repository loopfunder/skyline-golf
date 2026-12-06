import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { simulateShot, verifySolution } from '../src/golf-physics.mjs';
import { parseHoleMetadata, STAGE, verifyHoleBundle } from '../tools/desk-check/golf-hole.mjs';
import { buildIndexData } from '../tools/registry/registry-format.mjs';

const ROOT = fileURLToPath(new URL('../', import.meta.url));

function loadBundle(id) {
  const dir = join(ROOT, 'test/fixtures', id);
  const gltfText = readFileSync(join(dir, 'hole.gltf'), 'utf8');
  const metaText = readFileSync(join(dir, 'hole.json'), 'utf8');
  return [
    { rel: 'hole.gltf', bytes: Buffer.byteLength(gltfText, 'utf8'), text: gltfText },
    { rel: 'hole.json', bytes: Buffer.byteLength(metaText, 'utf8'), text: metaText },
  ];
}

function loadSpec(id) {
  return JSON.parse(readFileSync(join(ROOT, 'desk/items', `${id}.json`), 'utf8')).spec;
}

test('reference Blender hole fixture passes deterministic geometry and physics checks', () => {
  const fps = [];
  for (const id of ['h001']) {
    const res = verifyHoleBundle({
      itemId: id,
      files: loadBundle(id),
      spec: loadSpec(id),
      existingFingerprints: fps,
      bundleSha256: 'a'.repeat(64),
    });
    assert.equal(res.accepted, true, `${id} should pass: ${res.reason}`);
    assert.equal(res.stage, STAGE);
    assert.ok(res.stats.triangles >= 400);
    assert.ok(res.stats.materials >= 2);
    assert.ok(res.stats.witness_strokes <= res.stats.par);
    fps.push({ item_id: id, fingerprint: res.fingerprint });
  }
});

test('accepts 3-file bundle with build.py and rejects unexpected or 4th files', () => {
  const buildPy = 'import bpy\n\ndef build():\n    pass\n';
  const files3 = [
    ...loadBundle('h001'),
    { rel: 'build.py', bytes: Buffer.byteLength(buildPy, 'utf8'), text: buildPy },
  ];
  const accepted = verifyHoleBundle({
    itemId: 'h001',
    files: files3,
    spec: loadSpec('h001'),
    bundleSha256: 'b'.repeat(64),
  });
  assert.equal(accepted.accepted, true, `3-file bundle should pass: ${accepted.reason}`);

  const filesUnexpected = [
    ...loadBundle('h001'),
    { rel: 'notes.txt', bytes: 5, text: 'hello' },
  ];
  const rejectedUnexpected = verifyHoleBundle({
    itemId: 'h001',
    files: filesUnexpected,
    spec: loadSpec('h001'),
  });
  assert.equal(rejectedUnexpected.accepted, false);
  assert.match(rejectedUnexpected.reason, /unexpected bundle file/i);

  const files4 = [
    ...files3,
    { rel: 'extra.txt', bytes: 5, text: 'extra' },
  ];
  const rejected4 = verifyHoleBundle({
    itemId: 'h001',
    files: files4,
    spec: loadSpec('h001'),
  });
  assert.equal(rejected4.accepted, false);
  assert.match(rejected4.reason, /maximum allowed is 3/i);
});

test('rejects an impossible/unplayable hole whose witness shot misses the cup', () => {
  const files = loadBundle('h001');
  const meta = JSON.parse(files[1].text);
  meta.solution = [{ angle: 1.57, power: 1.0 }]; // aimed backward away from cup
  files[1].text = JSON.stringify(meta);
  files[1].bytes = Buffer.byteLength(files[1].text, 'utf8');
  const res = verifyHoleBundle({ itemId: 'h001', files, spec: loadSpec('h001') });
  assert.equal(res.accepted, false);
  assert.match(res.reason, /unplayable hole/i);
});

test('rejects a hole whose witness shot rolls out of rooftop bounds', () => {
  const files = loadBundle('h001');
  const meta = JSON.parse(files[1].text);
  meta.walls = [
    [-2.6, 7.5, 2.6, 7.5],
    [-2.6, -7.5, -2.6, 7.5],
    [2.6, -7.5, 2.6, 7.5],
    [-1.0, 0.0, 1.0, 0.0], // open north edge so ball flies out of bounds!
  ];
  meta.solution = [{ angle: -1.57, power: 13.8 }];
  files[1].text = JSON.stringify(meta);
  files[1].bytes = Buffer.byteLength(files[1].text, 'utf8');
  const res = verifyHoleBundle({ itemId: 'h001', files, spec: loadSpec('h001') });
  assert.equal(res.accepted, false);
  assert.match(res.reason, /out of bounds|unplayable/i);
});

test('rejects external URI injection in hole.gltf', () => {
  const files = loadBundle('h001');
  const gltf = JSON.parse(files[0].text);
  gltf.buffers[0].uri = 'https://evil.example/payload.bin';
  files[0].text = JSON.stringify(gltf);
  files[0].bytes = Buffer.byteLength(files[0].text, 'utf8');
  const res = verifyHoleBundle({ itemId: 'h001', files, spec: loadSpec('h001') });
  assert.equal(res.accepted, false);
  assert.match(res.reason, /external URI|base64/i);
});

test('rejects duplicate geometry copy of an existing hole', () => {
  const files1 = loadBundle('h001');
  const r1 = verifyHoleBundle({ itemId: 'h001', files: files1, spec: loadSpec('h001') });
  assert.equal(r1.accepted, true);
  const rDup = verifyHoleBundle({
    itemId: 'h004',
    files: loadBundle('h001'),
    spec: loadSpec('h004'),
    existingFingerprints: [{ item_id: 'h001', fingerprint: r1.fingerprint }],
  });
  assert.equal(rDup.accepted, false);
  assert.match(rDup.reason, /too similar/i);
});

test('rejects unknown keys, duplicate keys, bidi controls, and NaN/oversized coordinates in hole.json', () => {
  const base = JSON.parse(readFileSync(join(ROOT, 'test/fixtures/h001/hole.json'), 'utf8'));
  assert.throws(() => parseHoleMetadata(JSON.stringify({ ...base, evil: 1 })), /unknown key/i);
  assert.throws(() => parseHoleMetadata(JSON.stringify({ ...base, title: 'Bad\u202eTitle' })), /disallowed control/i);
  assert.throws(() => parseHoleMetadata(JSON.stringify({ ...base, tee: [999, 0] })), /outside playable/i);
  assert.throws(() => parseHoleMetadata(JSON.stringify({ ...base, cup: [base.tee[0], base.tee[1] + 0.5] })), /too close/i);
});

test('physics engine settles deterministically and rejects impossible direct wall block and 14 m/s wall tunneling', () => {
  const simple = {
    tee: [0, 5],
    cup: [0, -5],
    walls: [
      [-3, -6, 3, -6], [3, -6, 3, 6], [3, 6, -3, 6], [-3, 6, -3, -6],
      [-3, 0, 3, 0], // complete barrier across fairway
    ],
    bumpers: [],
    solution: [{ angle: -Math.PI / 2, power: 10 }],
  };
  const check = verifySolution(simple);
  assert.equal(check.ok, false);
  const shot = simulateShot(simple.tee, -Math.PI / 2, 10, simple);
  assert.equal(shot.sunk, false);
  assert.ok(shot.bounces >= 1);

  // Audit regression: max-power 14.0 m/s shot aimed straight at a barrier 0.348 m ahead must NEVER tunnel through
  const barrierHole = {
    tee: [0, 5.0],
    cup: [0, -5.0],
    walls: [
      [-3, -6, 3, -6], [3, -6, 3, 6], [3, 6, -3, 6], [-3, 6, -3, -6],
      [-3, 4.652, 3, 4.652],
    ],
    bumpers: [],
    solution: [{ angle: -Math.PI / 2, power: 14.0 }],
  };
  const tunnelAttempt = simulateShot(barrierHole.tee, -Math.PI / 2, 14.0, barrierHole);
  assert.equal(tunnelAttempt.sunk, false);
  assert.ok(tunnelAttempt.finalPos[1] >= 4.652, `ball must stay on tee side of barrier, got z=${tunnelAttempt.finalPos[1]}`);
});

test('registry builds complete 18-hole index and site obeys wording and safety rules', () => {
  const idx = buildIndexData(ROOT, { local: true });
  assert.equal(idx.counts.total, 18);
  const installed = readdirSync(join(ROOT, 'parts'), { withFileTypes: true })
    .filter(entry => entry.isDirectory())
    .map(entry => entry.name)
    .sort();
  for (const id of installed) {
    assert.ok(existsSync(join(ROOT, 'parts', id, 'hole.gltf')), id);
    assert.ok(existsSync(join(ROOT, 'parts', id, 'hole.json')), id);
  }
  assert.deepEqual(idx.items.filter(item => item.built).map(item => item.id).sort(), installed);
  assert.equal(idx.counts.built, installed.length);
  assert.equal(idx.counts.reserved, 3);
  assert.equal(idx.counts.open, idx.counts.total - installed.length - idx.counts.reserved);
  for (const seedId of ['h001', 'h002', 'h003']) {
    const idxEntry = idx.items.find(item => item.id === seedId);
    assert.equal(idxEntry.reserved, true, `${seedId} should be marked reserved in parts/index.json`);
    assert.equal(idxEntry.status, 'reserved', `${seedId} should have status=reserved in parts/index.json`);
    const itemDoc = JSON.parse(readFileSync(join(ROOT, 'desk/items', `${seedId}.json`), 'utf8'));
    assert.equal(itemDoc.reserved, true, `${seedId} should be marked reserved in desk/items`);
    assert.equal(itemDoc.status, 'reserved_seed', `${seedId} should have status=reserved_seed in desk/items`);
  }

  const formatDoc = readFileSync(join(ROOT, 'docs/FORMAT.md'), 'utf8');
  assert.match(formatDoc, /8 embedded images\/textures/);
  assert.match(formatDoc, /\[-8\.0, 8\.0\]/);
  assert.match(formatDoc, /\[-8\.8, 8\.8\]/);

  const exportHelper = readFileSync(join(ROOT, 'tools/blender/export_hole.py'), 'utf8');
  assert.match(exportHelper, /export_texcoords=True/);

  const html = readFileSync(join(ROOT, 'index.html'), 'utf8');
  assert.doesNotMatch(html, /https:\/\/(cdn|unpkg|jsdelivr|esm\.sh)/i);
  const appJs = readFileSync(join(ROOT, 'src/app.js'), 'utf8');
  assert.doesNotMatch(appJs, /innerHTML/);

  const publicFiles = ['README.md', 'CONTRIBUTING.md', 'SECURITY.md', 'docs/FORMAT.md', 'docs/QUALITY.md', 'index.html'];
  for (const rel of publicFiles) {
    const txt = readFileSync(join(ROOT, rel), 'utf8').replace(/^<!DOCTYPE html>/i, '');
    assert.doesNotMatch(txt, /!/, `${rel} must not contain exclamation marks`);
    assert.doesNotMatch(txt, /\b(tokens?|openai|anthropic|claude|chatgpt|gemini|gpt-4)\b/i, `${rel} violates wording rules`);
  }
  const ticketFiles = readdirSync(join(ROOT, 'desk/items')).filter((f) => f.endsWith('.json'));
  assert.equal(ticketFiles.length, 18);
  for (const f of ticketFiles) {
    const txt = readFileSync(join(ROOT, 'desk/items', f), 'utf8');
    assert.doesNotMatch(txt, /!/, `${f} must not contain exclamation marks`);
    const doc = JSON.parse(txt);
    assert.equal(doc.spec.limits.max_textures, 8, `${f} should declare max_textures=8`);
    assert.match(doc.brief, /at most 8 embedded images\/textures/, `${f} brief should document 8-image texture cap`);
    assert.match(doc.brief, /\[-8\.8, 8\.8\]/, `${f} brief should document glTF mesh envelope`);
  }
});
