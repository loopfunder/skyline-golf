// Helper tool: searches for a clean 1- or 2-stroke verified witness solution for a hole.json using src/golf-physics.mjs.
import { readFileSync, writeFileSync } from 'node:fs';
import { dist2D, simulateShot, verifySolution } from '../../src/golf-physics.mjs';

export function findWitnessSolution(hole) {
  // Try 1-stroke hole-in-one / bank shot first
  const oneStroke = searchOneShot(hole.tee, hole);
  if (oneStroke) return [oneStroke];

  // Otherwise find best 1st shot landing zones that have a clean 2nd shot to cup
  const candidates = [];
  for (let ai = 0; ai < 72; ai++) {
    const angle = -Math.PI + (ai / 72) * Math.PI * 2;
    for (const power of [4.5, 6.5, 8.5, 10.5, 12.5]) {
      const r1 = simulateShot(hole.tee, angle, power, hole);
      if (r1.outOfBounds || r1.timedOut) continue;
      if (r1.sunk) return [{ angle: Number(angle.toFixed(5)), power }];
      const d = dist2D(r1.finalPos[0], r1.finalPos[1], hole.cup[0], hole.cup[1]);
      candidates.push({ angle, power, pos: r1.finalPos, d });
    }
  }
  candidates.sort((a, b) => a.d - b.d);

  // Deduplicate landing zones and search 2nd shot from top 40 landing spots
  const tried = [];
  for (const c of candidates) {
    if (tried.some((t) => dist2D(t[0], t[1], c.pos[0], c.pos[1]) < 0.6)) continue;
    tried.push(c.pos);
    const s2 = searchOneShot(c.pos, hole);
    if (s2) {
      return [
        { angle: Number(c.angle.toFixed(5)), power: c.power },
        s2,
      ];
    }
    if (tried.length >= 45) break;
  }
  return null;
}

function searchOneShot(fromPos, hole) {
  const direct = Math.atan2(hole.cup[1] - fromPos[1], hole.cup[0] - fromPos[0]);
  const dist = dist2D(fromPos[0], fromPos[1], hole.cup[0], hole.cup[1]);
  // Dense sweep near direct angle + full 360 sweep for bank shots
  const angles = [];
  for (let d = -0.35; d <= 0.35; d += 0.025) angles.push(direct + d);
  for (let ai = 0; ai < 96; ai++) angles.push(-Math.PI + (ai / 96) * Math.PI * 2);

  const powers = [];
  const est = Math.min(13.5, Math.max(1.2, Math.sqrt(2 * 1.8 * dist) + 0.6));
  for (let dp = -2.0; dp <= 3.0; dp += 0.35) {
    const p = est + dp;
    if (p >= 0.8 && p <= 13.8) powers.push(Number(p.toFixed(3)));
  }
  for (let p = 3.0; p <= 13.5; p += 1.0) powers.push(p);

  for (const angle of angles) {
    for (const power of powers) {
      const r = simulateShot(fromPos, angle, power, hole);
      if (r.sunk) {
        return { angle: Number(angle.toFixed(5)), power: Number(power.toFixed(3)) };
      }
    }
  }
  return null;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const paths = process.argv.slice(2);
  for (const p of paths) {
    const meta = JSON.parse(readFileSync(p, 'utf8'));
    const sol = findWitnessSolution(meta);
    if (!sol) {
      console.error(`NO SOLUTION FOUND for ${p}`);
      process.exitCode = 1;
      continue;
    }
    meta.solution = sol;
    const check = verifySolution(meta);
    if (!check.ok) {
      console.error(`VERIFY FAILED for ${p}: ${check.reason}`);
      process.exitCode = 1;
      continue;
    }
    writeFileSync(p, `${JSON.stringify(meta, null, 2)}\n`, 'utf8');
    console.log(`SOLVED ${p}: ${check.strokes} stroke(s), ${check.bounces} bounce(s) -> ${JSON.stringify(sol)}`);
  }
}
