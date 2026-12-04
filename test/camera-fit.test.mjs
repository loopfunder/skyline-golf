import test from 'node:test';
import assert from 'node:assert/strict';
import { overheadHeight } from '../src/camera-fit.js';

test('the overhead camera rises until the whole course fits the canvas', () => {
  const tanV = Math.tan((46 * Math.PI) / 360);
  for (const [w, d, aspect] of [[14, 24, 2.2], [14, 24, 0.85], [30, 10, 0.5], [8, 8, 1.6]]) {
    const h = overheadHeight(w, d, aspect);
    assert.ok(2 * h * tanV >= Math.min(d, 2 * 60 * tanV), `depth ${d} fits at aspect ${aspect}`);
    assert.ok(2 * h * tanV * aspect >= Math.min(w, 2 * 60 * tanV * aspect), `width ${w} fits at aspect ${aspect}`);
    assert.ok(h >= 12 && h <= 60);
  }
  assert.ok(overheadHeight(14, 24, 2.2) > 21.5, 'a wide, short canvas needs more height than the old fixed 21.5');
  assert.equal(overheadHeight(0, 0, 1), 12);
  assert.equal(overheadHeight(NaN, undefined, NaN), 12);
});
