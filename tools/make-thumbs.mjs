// Generates lightweight SVG blueprint thumbnails for Skyline Rooftop Mini-Golf holes and open slots.
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { simulateShot } from '../src/golf-physics.mjs';

const ROOT = fileURLToPath(new URL('../', import.meta.url));

function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function mapPt(x, z) {
  // Map X [-8..8], Z [-12..12] into SVG viewport [40..360] x [28..232] (landscape rotated: Z -> X, X -> Y)
  const sx = 200 + (z / 12.0) * 155;
  const sy = 130 + (x / 8.0) * 92;
  return [sx.toFixed(1), sy.toFixed(1)];
}

export function renderBuiltThumb(item, meta) {
  const wallsSvg = meta.walls.map(([x1, z1, x2, z2]) => {
    const [ax, ay] = mapPt(x1, z1);
    const [bx, by] = mapPt(x2, z2);
    return `<line x1="${ax}" y1="${ay}" x2="${bx}" y2="${by}" stroke="#e7b86a" stroke-width="4.5" stroke-linecap="round"/>`;
  }).join('');

  const bumpersSvg = (meta.bumpers || []).map(([bx, bz, br]) => {
    const [cx, cy] = mapPt(bx, bz);
    const r = Math.max(4, (br / 12.0) * 155).toFixed(1);
    return `<circle cx="${cx}" cy="${cy}" r="${r}" fill="#d97a4a" stroke="#f7e3c3" stroke-width="1.8"/>`;
  }).join('');

  // Trace witness solution path
  const pts = [];
  let pos = [...meta.tee];
  for (const s of meta.solution || []) {
    const res = simulateShot(pos, s.angle, s.power, meta, { recordTrail: true });
    for (const p of res.trail || []) {
      const [sx, sy] = mapPt(p[0], p[1]);
      pts.push(`${sx},${sy}`);
    }
    pos = res.finalPos;
    if (res.sunk) break;
  }
  const trailSvg = pts.length > 1
    ? `<polyline points="${pts.join(' ')}" fill="none" stroke="#ffffff" stroke-opacity="0.72" stroke-width="1.8" stroke-dasharray="4 3"/>`
    : '';

  const [tx, ty] = mapPt(meta.tee[0], meta.tee[1]);
  const [cx, cy] = mapPt(meta.cup[0], meta.cup[1]);

  return [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 260" width="400" height="260">`,
    `<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#172334"/><stop offset="100%" stop-color="#0f1722"/></linearGradient></defs>`,
    `<rect width="400" height="260" rx="14" fill="url(#bg)"/>`,
    `<rect x="26" y="24" width="348" height="212" rx="10" fill="#235c3e" fill-opacity="0.52" stroke="#3c7a57" stroke-width="1.2"/>`,
    trailSvg,
    wallsSvg,
    bumpersSvg,
    `<circle cx="${tx}" cy="${ty}" r="5.5" fill="#fffdf8" stroke="#182230" stroke-width="1.6"/>`,
    `<circle cx="${cx}" cy="${cy}" r="6.5" fill="#101418" stroke="#f4d06f" stroke-width="2"/>`,
    `<line x1="${cx}" y1="${cy}" x2="${cx}" y2="${(Number(cy) - 18).toFixed(1)}" stroke="#f4d06f" stroke-width="1.8"/>`,
    `<polygon points="${cx},${(Number(cy) - 18).toFixed(1)} ${(Number(cx) + 12).toFixed(1)},${(Number(cy) - 13).toFixed(1)} ${cx},${(Number(cy) - 8).toFixed(1)}" fill="#e95f44"/>`,
    `<text x="20" y="248" font-family="system-ui, sans-serif" font-size="11.5" font-weight="600" fill="#eef3f8">${esc(item.title)} · Par ${esc(Number(meta.par))}</text>`,
    `</svg>\n`,
  ].join('');
}

export function renderOpenSlotThumb(item) {
  const tierColor = item.spec.tier === 'showcase' ? '#e2984a' : item.spec.tier === 'standard' ? '#5bb08a' : '#6ea8dc';
  return [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 260" width="400" height="260">`,
    `<rect width="400" height="260" rx="14" fill="#182230"/>`,
    `<rect x="34" y="34" width="332" height="176" rx="10" fill="#1f332a" stroke="${tierColor}" stroke-width="1.8" stroke-dasharray="6 5"/>`,
    `<circle cx="92" cy="122" r="7" fill="#ffffff" fill-opacity="0.85"/>`,
    `<circle cx="308" cy="122" r="8" fill="#10151c" stroke="#f4d06f" stroke-width="2"/>`,
    `<path d="M 104 122 Q 200 72 296 122" fill="none" stroke="${tierColor}" stroke-width="2" stroke-dasharray="5 4"/>`,
    `<text x="34" y="232" font-family="system-ui, sans-serif" font-size="12" font-weight="600" fill="#e6edf5">${esc(item.title)}</text>`,
    `<text x="366" y="232" text-anchor="end" font-family="system-ui, sans-serif" font-size="11" fill="${tierColor}">Open · ${esc(item.spec.tier)}</text>`,
    `</svg>\n`,
  ].join('');
}

export function generateAllThumbs(root = ROOT) {
  const itemsDir = join(root, 'desk/items');
  const partsDir = join(root, 'parts');
  const thumbsDir = join(root, 'thumbs');
  mkdirSync(thumbsDir, { recursive: true });
  const files = readdirSync(itemsDir).filter((f) => /^h\d{3}\.json$/.test(f)).sort();
  let builtCount = 0;
  for (const f of files) {
    const item = JSON.parse(readFileSync(join(itemsDir, f), 'utf8'));
    const id = item.item_id;
    writeFileSync(join(thumbsDir, `slot-${id}.svg`), renderOpenSlotThumb(item), 'utf8');
    const metaPath = join(partsDir, id, 'hole.json');
    if (existsSync(metaPath)) {
      const meta = JSON.parse(readFileSync(metaPath, 'utf8'));
      writeFileSync(join(thumbsDir, `${id}.svg`), renderBuiltThumb(item, meta), 'utf8');
      builtCount++;
    }
  }
  console.log(`THUMBS OK: wrote ${files.length} slot SVGs and ${builtCount} built hole SVGs`);
}

if (import.meta.url === `file://${process.argv[1]}`) {
  generateAllThumbs();
}
