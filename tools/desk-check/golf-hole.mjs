// Pure-Node deterministic verifier for Skyline Rooftop Mini-Golf (Rung 1 embedded glTF 2.0 bundles).
// Verifies strict hole.json gameplay metadata, glTF 2.0 geometry integrity (zero external URIs, bounds,
// triangle and PBR material budgets, tee/cup coverage, duplicate guard), and deterministic physics solvability.
import { existsSync, lstatSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { countFloatingIslands, geometryDistance, inspectGltfGeometry, MAX_GLTF_BYTES } from './lib/glb-geometry.mjs';
import { parseStrictJson } from './lib/strict-json.mjs';
import {
  BALL_RADIUS,
  CUP_RADIUS,
  dist2D,
  MAX_PUTT_POWER,
  MIN_PUTT_POWER,
  PLAY_BOUNDS,
  pointToSegment,
  verifySolution,
} from '../../src/golf-physics.mjs';

export const STAGE = 'golf-hole';
export const MAX_BUNDLE_FILES = 3;
export const MAX_BUNDLE_BYTES = 8 * 1024 * 1024;
export const ALLOWED_BUNDLE_FILES = new Set(['build.py', 'hole.gltf', 'hole.json']);
export const ALLOWED_LICENCES = new Set(['CC0-1.0', 'CC-BY-4.0']);

export const TIER_TRIANGLE_RANGES = {
  starter: { min: 400, max: 8000 },
  standard: { min: 800, max: 14000 },
  showcase: { min: 1400, max: 24000 },
};

const HOLE_META_KEYS = new Set([
  'title',
  'note',
  'licence',
  'tool',
  'tool_version',
  'par',
  'tee',
  'cup',
  'walls',
  'bumpers',
  'solution',
]);
const SHOT_KEYS = new Set(['angle', 'power']);
const DISALLOWED_TEXT_RE = /[\x00-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028\u2029\u202a-\u202e\u2060\u2066-\u2069\ufeff]/;

function checkCleanTextField(name, value, minLen, maxLen) {
  if (typeof value !== 'string') {
    throw new Error(`hole.json ${name} is missing (needs ${minLen} to ${maxLen} characters)`);
  }
  if (DISALLOWED_TEXT_RE.test(value)) {
    throw new Error(`hole.json ${name} contains disallowed control, bidi, or zero-width characters`);
  }
  const trimmed = value.trim();
  if (trimmed.length < minLen || trimmed.length > maxLen) {
    throw new Error(`hole.json ${name} length ${trimmed.length}, needs ${minLen} to ${maxLen} single-line characters`);
  }
  return trimmed;
}

function isFiniteCoord(v, lo, hi) {
  return typeof v === 'number' && Number.isFinite(v) && v >= lo && v <= hi;
}

function parsePoint2(val, name) {
  if (!Array.isArray(val) || val.length !== 2) {
    throw new Error(`hole.json ${name} must be a 2-number array [x, z]`);
  }
  const [x, z] = val;
  if (!isFiniteCoord(x, PLAY_BOUNDS.minX + 0.3, PLAY_BOUNDS.maxX - 0.3) ||
      !isFiniteCoord(z, PLAY_BOUNDS.minZ + 0.3, PLAY_BOUNDS.maxZ - 0.3)) {
    throw new Error(`hole.json ${name} (${x}, ${z}) lies outside playable rooftop deck`);
  }
  return [x, z];
}

export function parseHoleMetadata(rawText) {
  if (typeof rawText !== 'string' || !rawText.length || Buffer.byteLength(rawText, 'utf8') > 16384) {
    throw new Error('hole.json is empty or exceeds 16384 bytes');
  }
  let doc;
  try {
    doc = parseStrictJson(rawText, { maxDepth: 5, unsignedIntegers: false });
  } catch (err) {
    throw new Error(`hole.json is not valid JSON (${err.message})`);
  }
  if (!doc || typeof doc !== 'object' || Array.isArray(doc)) {
    throw new Error('hole.json must be a JSON object');
  }
  for (const key of Object.keys(doc)) {
    if (!HOLE_META_KEYS.has(key)) {
      throw new Error(`hole.json has unknown key '${key}'`);
    }
  }

  const title = checkCleanTextField('title', doc.title, 3, 80);
  const note = checkCleanTextField('note', doc.note, 10, 240);
  if (typeof doc.licence !== 'string' || !ALLOWED_LICENCES.has(doc.licence)) {
    throw new Error(`hole.json licence '${doc.licence ?? 'missing'}' is not allowed (needed CC0-1.0 or CC-BY-4.0)`);
  }
  const tool = checkCleanTextField('tool', doc.tool, 2, 60);
  const tool_version = checkCleanTextField('tool_version', doc.tool_version, 1, 40);

  if (!Number.isInteger(doc.par) || doc.par < 2 || doc.par > 5) {
    throw new Error('hole.json par must be an integer between 2 and 5');
  }
  const tee = parsePoint2(doc.tee, 'tee');
  const cup = parsePoint2(doc.cup, 'cup');
  const teeCupDist = dist2D(tee[0], tee[1], cup[0], cup[1]);
  if (teeCupDist < 4.0) {
    throw new Error(`tee and cup are too close (${teeCupDist.toFixed(2)} m, need at least 4.0 m)`);
  }

  if (!Array.isArray(doc.walls) || doc.walls.length < 4 || doc.walls.length > 48) {
    throw new Error('hole.json walls must contain 4 to 48 wall segments [x1, z1, x2, z2]');
  }
  const walls = [];
  const seenWalls = new Set();
  for (let i = 0; i < doc.walls.length; i++) {
    const seg = doc.walls[i];
    if (!Array.isArray(seg) || seg.length !== 4) {
      throw new Error(`hole.json walls[${i}] must be [x1, z1, x2, z2]`);
    }
    const [x1, z1, x2, z2] = seg;
    if (!isFiniteCoord(x1, PLAY_BOUNDS.minX, PLAY_BOUNDS.maxX) ||
        !isFiniteCoord(x2, PLAY_BOUNDS.minX, PLAY_BOUNDS.maxX) ||
        !isFiniteCoord(z1, PLAY_BOUNDS.minZ, PLAY_BOUNDS.maxZ) ||
        !isFiniteCoord(z2, PLAY_BOUNDS.minZ, PLAY_BOUNDS.maxZ)) {
      throw new Error(`hole.json walls[${i}] lies outside playable deck bounds`);
    }
    const len = dist2D(x1, z1, x2, z2);
    if (len < 0.25 || len > 25.0) {
      throw new Error(`hole.json walls[${i}] length ${len.toFixed(2)} m is out of range (0.25..25.0 m)`);
    }
    if (pointToSegment(tee[0], tee[1], x1, z1, x2, z2).dist < BALL_RADIUS + 0.14) {
      throw new Error(`hole.json walls[${i}] overlaps the tee clearance zone`);
    }
    if (pointToSegment(cup[0], cup[1], x1, z1, x2, z2).dist < CUP_RADIUS + 0.10) {
      throw new Error(`hole.json walls[${i}] overlaps the cup clearance zone`);
    }
    const a = `${x1.toFixed(2)},${z1.toFixed(2)}`;
    const b = `${x2.toFixed(2)},${z2.toFixed(2)}`;
    const wKey = a < b ? `${a}|${b}` : `${b}|${a}`;
    if (seenWalls.has(wKey)) {
      throw new Error(`hole.json walls[${i}] duplicates an existing wall segment`);
    }
    seenWalls.add(wKey);
    walls.push([x1, z1, x2, z2]);
  }

  const bumpers = [];
  const seenBumpers = new Set();
  if (doc.bumpers !== undefined) {
    if (!Array.isArray(doc.bumpers) || doc.bumpers.length > 16) {
      throw new Error('hole.json bumpers must be an array of at most 16 circular bumpers [x, z, r]');
    }
    for (let i = 0; i < doc.bumpers.length; i++) {
      const b = doc.bumpers[i];
      if (!Array.isArray(b) || b.length !== 3) {
        throw new Error(`hole.json bumpers[${i}] must be [x, z, radius]`);
      }
      const [bx, bz, br] = b;
      if (!isFiniteCoord(bx, PLAY_BOUNDS.minX + 0.2, PLAY_BOUNDS.maxX - 0.2) ||
          !isFiniteCoord(bz, PLAY_BOUNDS.minZ + 0.2, PLAY_BOUNDS.maxZ - 0.2) ||
          !isFiniteCoord(br, 0.18, 1.6)) {
        throw new Error(`hole.json bumpers[${i}] has out-of-range coordinates or radius (0.18..1.6 m)`);
      }
      if (dist2D(tee[0], tee[1], bx, bz) < br + BALL_RADIUS + 0.20) {
        throw new Error(`hole.json bumpers[${i}] overlaps the tee`);
      }
      if (dist2D(cup[0], cup[1], bx, bz) < br + CUP_RADIUS + 0.16) {
        throw new Error(`hole.json bumpers[${i}] overlaps the cup`);
      }
      const bKey = `${bx.toFixed(2)},${bz.toFixed(2)}`;
      if (seenBumpers.has(bKey)) {
        throw new Error(`hole.json bumpers[${i}] duplicates an existing bumper position`);
      }
      seenBumpers.add(bKey);
      bumpers.push([bx, bz, br]);
    }
  }

  if (!Array.isArray(doc.solution) || doc.solution.length < 1 || doc.solution.length > doc.par) {
    throw new Error(`hole.json solution must contain 1 to ${doc.par} witness shots`);
  }
  const solution = [];
  for (let i = 0; i < doc.solution.length; i++) {
    const s = doc.solution[i];
    if (!s || typeof s !== 'object' || Array.isArray(s)) {
      throw new Error(`hole.json solution[${i}] must be an object { angle, power }`);
    }
    for (const k of Object.keys(s)) {
      if (!SHOT_KEYS.has(k)) throw new Error(`hole.json solution[${i}] has unknown key '${k}'`);
    }
    if (!isFiniteCoord(s.angle, -Math.PI * 2, Math.PI * 2)) {
      throw new Error(`hole.json solution[${i}].angle must be a finite radian angle in [-2pi, 2pi]`);
    }
    if (!isFiniteCoord(s.power, MIN_PUTT_POWER, MAX_PUTT_POWER)) {
      throw new Error(`hole.json solution[${i}].power must be in [${MIN_PUTT_POWER}, ${MAX_PUTT_POWER}]`);
    }
    solution.push({ angle: s.angle, power: s.power });
  }

  return {
    title,
    note,
    licence: doc.licence,
    tool,
    tool_version,
    par: doc.par,
    tee,
    cup,
    walls,
    bumpers,
    solution,
  };
}

export function loadExistingHolesContext(partsDir, excludeItemId = null) {
  const fingerprints = [];
  if (!existsSync(partsDir) || !lstatSync(partsDir).isDirectory()) {
    return { fingerprints };
  }
  for (const name of readdirSync(partsDir).sort()) {
    if (name === excludeItemId || name.startsWith('.') || name === 'index.json') continue;
    const slotDir = join(partsDir, name);
    if (!lstatSync(slotDir).isDirectory()) continue;
    const gltfPath = join(slotDir, 'hole.gltf');
    if (!existsSync(gltfPath) || !lstatSync(gltfPath).isFile()) continue;
    try {
      const geom = inspectGltfGeometry(readFileSync(gltfPath), { maxTriangles: 40_000, maxVertices: 120_000, fastContext: true });
      if (geom.ok && geom.fingerprint) {
        fingerprints.push({ item_id: name, fingerprint: geom.fingerprint });
      }
    } catch {
      // Skip unreadable sibling entries; registry verification catches corrupted slots independently.
    }
  }
  return { fingerprints };
}

export function verifyHoleBundle({
  itemId,
  files,
  spec,
  existingFingerprints = [],
  bundleSha256 = '',
}) {
  const fail = (reason) => ({
    stage: STAGE,
    item_id: itemId,
    bundle_sha256: bundleSha256,
    accepted: false,
    reason,
  });

  if (!Array.isArray(files) || files.length === 0) {
    return fail('found 0 files in bundle, need hole.gltf and hole.json (plus optional build.py)');
  }
  const maxFiles = Math.min(spec?.limits?.max_files ?? MAX_BUNDLE_FILES, MAX_BUNDLE_FILES);
  if (files.length > maxFiles) {
    return fail(`found ${files.length} files in bundle, maximum allowed is ${maxFiles} (build.py, hole.gltf, and hole.json)`);
  }

  const maxBytes = spec?.limits?.max_bytes ?? MAX_BUNDLE_BYTES;
  let totalBytes = 0;
  const byRel = new Map();
  for (const file of files) {
    const rel = String(file.rel ?? '');
    if (!ALLOWED_BUNDLE_FILES.has(rel)) {
      return fail(`unexpected bundle file '${rel}', only build.py, hole.gltf, and hole.json are allowed`);
    }
    if (byRel.has(rel)) {
      return fail(`duplicate bundle file '${rel}'`);
    }
    const bytes = Number(file.bytes ?? Buffer.byteLength(file.text ?? '', 'utf8'));
    totalBytes += bytes;
    byRel.set(rel, { ...file, bytes });
  }
  if (!byRel.has('hole.gltf') || !byRel.has('hole.json')) {
    return fail('bundle must contain both hole.gltf and hole.json');
  }
  if (totalBytes > maxBytes) {
    return fail(`bundle total ${totalBytes} bytes exceeds the ${maxBytes} byte limit`);
  }

  let meta;
  try {
    meta = parseHoleMetadata(byRel.get('hole.json').text);
  } catch (err) {
    return fail(err.message);
  }

  // Enforce spec par and obstacle constraints.
  if (spec?.par_range) {
    if (meta.par < spec.par_range[0] || meta.par > spec.par_range[1]) {
      return fail(`hole par ${meta.par} is outside slot range [${spec.par_range[0]}, ${spec.par_range[1]}]`);
    }
  }
  const minObstacles = spec?.min_internal_walls_or_bumpers ?? 0;
  const obstacleCount = Math.max(0, meta.walls.length - 4) + meta.bumpers.length;
  if (obstacleCount < minObstacles) {
    return fail(`hole needs at least ${minObstacles} internal walls or bumpers for this tier, found ${obstacleCount}`);
  }

  // Deterministic physics solvability check (proves the hole is genuinely playable & beatable within par!).
  const solved = verifySolution(meta);
  if (!solved.ok) {
    return fail(`unplayable hole: ${solved.reason}`);
  }

  // Deterministic glTF 2.0 geometry check.
  const tier = spec?.tier ?? 'starter';
  const triRange = spec?.triangle_range ?? TIER_TRIANGLE_RANGES[tier] ?? TIER_TRIANGLE_RANGES.starter;
  const gltfText = byRel.get('hole.gltf').text;
  if (Buffer.byteLength(gltfText, 'utf8') > MAX_GLTF_BYTES) {
    return fail(`hole.gltf exceeds ${MAX_GLTF_BYTES} bytes`);
  }

  const geom = inspectGltfGeometry(gltfText, {
    maxTriangles: triRange.max,
    maxVertices: Math.max(triRange.max * 4, 48_000),
    maxDegenerateRatio: 0.05,
  });
  if (!geom.ok) {
    return fail(geom.reason.replace(/part\.gltf/g, 'hole.gltf'));
  }
  if (geom.triangles < triRange.min) {
    return fail(`found ${geom.triangles} triangles in hole.gltf, ${tier} holes need at least ${triRange.min} triangles`);
  }
  if (geom.triangles > triRange.max) {
    return fail(`found ${geom.triangles} triangles in hole.gltf, maximum allowed for ${tier} is ${triRange.max}`);
  }
  if (geom.materials < 2 || geom.materials > 24) {
    return fail(`found ${geom.materials} PBR material(s) in hole.gltf, need between 2 and 24 distinct materials`);
  }

  // Bounding box check: must stay inside rooftop deck envelope and visually span both tee and cup!
  const b = geom.bounds;
  if (b.min[0] < PLAY_BOUNDS.minX - 0.8 || b.max[0] > PLAY_BOUNDS.maxX + 0.8 ||
      b.min[2] < PLAY_BOUNDS.minZ - 0.8 || b.max[2] > PLAY_BOUNDS.maxZ + 0.8) {
    return fail(`hole.gltf footprint [${b.min[0].toFixed(2)}..${b.max[0].toFixed(2)}, ${b.min[2].toFixed(2)}..${b.max[2].toFixed(2)}] exceeds rooftop bounds`);
  }
  if (b.min[1] < -1.6 || b.max[1] > 7.5) {
    return fail(`hole.gltf height Y [${b.min[1].toFixed(2)}..${b.max[1].toFixed(2)}] exceeds [-1.6, 7.5] m`);
  }
  if (meta.tee[0] < b.min[0] || meta.tee[0] > b.max[0] || meta.tee[1] < b.min[2] || meta.tee[1] > b.max[2]) {
    return fail('hole.gltf geometry bounding box does not cover the declared tee position');
  }
  if (meta.cup[0] < b.min[0] || meta.cup[0] > b.max[0] || meta.cup[1] < b.min[2] || meta.cup[1] > b.max[2]) {
    return fail('hole.gltf geometry bounding box does not cover the declared cup position');
  }
  if (b.extent[0] < 2.2 || b.extent[2] < 4.5 || b.extent[1] < 0.25) {
    return fail(`hole.gltf dimensions (${b.extent[0].toFixed(2)} x ${b.extent[1].toFixed(2)} x ${b.extent[2].toFixed(2)} m) are too small for a playable mini-golf hole`);
  }

  const floatingCount = countFloatingIslands(
    geom.islands,
    { axis: 1, value: b.min[1], label: 'deck base' },
    { connectTol: 0.12, partMinOnAxis: b.min[1] },
  );
  if (floatingCount > 12) {
    return fail(`hole.gltf has ${floatingCount} disconnected floating mesh islands (maximum 12 allowed)`);
  }

  for (const prev of existingFingerprints) {
    const d = geometryDistance(geom.fingerprint, prev.fingerprint);
    if (d < 0.08) {
      return fail(`hole.gltf geometry is too similar to existing hole ${prev.item_id} (distance ${d.toFixed(3)} < 0.080)`);
    }
  }

  return {
    stage: STAGE,
    item_id: itemId,
    bundle_sha256: bundleSha256,
    accepted: true,
    summary: `Par ${meta.par} hole (${solved.strokes}-stroke verified solution, ${geom.triangles} tris, ${geom.materials} materials)`,
    meta,
    fingerprint: geom.fingerprint,
    stats: {
      total_bytes: totalBytes,
      gltf_bytes: byRel.get('hole.gltf').bytes,
      meta_bytes: byRel.get('hole.json').bytes,
      triangles: geom.triangles,
      vertices: geom.vertices,
      materials: geom.materials,
      par: meta.par,
      witness_strokes: solved.strokes,
      witness_bounces: solved.bounces,
      walls: meta.walls.length,
      bumpers: meta.bumpers.length,
      bbox: {
        min: b.min.map((v) => Number(v.toFixed(3))),
        max: b.max.map((v) => Number(v.toFixed(3))),
        size: b.extent.map((v) => Number(v.toFixed(3))),
      },
    },
  };
}
