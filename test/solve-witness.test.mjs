import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { copyFileSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('..', import.meta.url));

test('solve-witness.mjs verifies valid user hole.json without overwriting it', () => {
  const dir = mkdtempSync(join(tmpdir(), 'golf-witness-'));
  try {
    const src = join(ROOT, 'parts/h013/hole.json');
    const dst = join(dir, 'hole.json');
    copyFileSync(src, dst);
    const before = readFileSync(dst, 'utf8');

    const run = spawnSync(process.execPath, [join(ROOT, 'tools/desk-check/solve-witness.mjs'), dst], {
      encoding: 'utf8',
    });
    assert.equal(run.status, 0, run.stderr || run.stdout);
    assert.match(run.stdout, /VERIFIED .*existing witness valid/i);
    assert.equal(readFileSync(dst, 'utf8'), before, 'valid hole.json must not be overwritten');
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
