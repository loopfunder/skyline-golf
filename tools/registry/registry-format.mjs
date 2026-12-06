// Project-owned registry formatter for Skyline Rooftop Mini-Golf.
import { createHash } from 'node:crypto';
import { existsSync, lstatSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { computeBundleDigest, decodeUtf8, loadProject, readBaseJson } from '../desk-check/lib/common.mjs';
import { verifyHoleBundle } from '../desk-check/golf-hole.mjs';
import { addedCredit, credit } from './history.mjs';
import { generateAllThumbs } from '../make-thumbs.mjs';

const ROOT = fileURLToPath(new URL('../../', import.meta.url));
const PARTS_DIR = join(ROOT, 'parts');
const INDEX_PATH = join(PARTS_DIR, 'index.json');
const SEED_AUTHOR = '~skyline-seed';

const SEED_ARRIVALS = {
  h001: '2026-12-02T20:00:00Z',
  h002: '2026-12-02T20:10:00Z',
  h003: '2026-12-02T20:20:00Z',
};

export { handleFrom, parseLog } from './history.mjs';

export function authorFrom(record) {
  return credit(record, loadProject(join(ROOT, 'desk/project.json')).desk_bot_id);
}

export function addedBy(relPath, cwd = ROOT) {
  return addedCredit(`parts/${relPath}`, cwd);
}

function collectBundleFiles(slotDir, prefix = '') {
  const out = [];
  for (const name of readdirSync(slotDir).sort()) {
    const abs = join(slotDir, name);
    const st = lstatSync(abs);
    if (st.isSymbolicLink() || name.startsWith('.')) continue;
    const rel = prefix ? `${prefix}/${name}` : name;
    if (st.isDirectory()) {
      out.push(...collectBundleFiles(abs, rel));
    } else if (st.isFile()) {
      const buf = readFileSync(abs);
      const decoded = decodeUtf8(buf);
      if (decoded.reason) throw new Error(`${rel}: ${decoded.reason}`);
      out.push({
        rel,
        bytes: buf.length,
        sha256: createHash('sha256').update(buf).digest('hex'),
        text: decoded.text,
      });
    }
  }
  out.sort((a, b) => Buffer.compare(Buffer.from(a.rel, 'utf8'), Buffer.from(b.rel, 'utf8')));
  return out;
}

function loadDeskCreditsMap(root) {
  const candidates = [process.env.DESK_CREDITS_PATH, join(root, 'desk/credits.json')].filter(Boolean);
  for (const p of candidates) {
    if (!existsSync(p)) continue;
    try {
      const doc = JSON.parse(readFileSync(p, 'utf8'));
      if (doc && typeof doc === 'object' && doc.items && typeof doc.items === 'object') return doc.items;
    } catch {
      // ignore unreadable fallback
    }
  }
  return {};
}

export function buildIndexData(root = ROOT, { local = false } = {}) {
  const project = loadProject(join(root, 'desk/project.json'));
  const kit = readBaseJson(join(root, 'desk/kit.json'));
  const deskCredits = loadDeskCreditsMap(root);
  const seedSet = new Set(kit.seedIds ?? []);
  const itemsDir = join(root, 'desk/items');
  const partsDir = join(root, 'parts');
  const itemFiles = readdirSync(itemsDir).filter((f) => /^h\d{3}\.json$/.test(f)).sort();

  const items = [];
  const fingerprints = [];

  for (const file of itemFiles) {
    const item = readBaseJson(join(itemsDir, file), { unsignedIntegers: false });
    const id = item.item_id;
    const slotDir = join(partsDir, id);
    const existsDir = existsSync(slotDir) && lstatSync(slotDir).isDirectory();

    let built = false;
    let builder = null;
    let arrivedAt = null;
    let hole = null;
    let geometry = null;
    let shotUrl = null;

    if (existsDir) {
      const files = collectBundleFiles(slotDir);
      if (files.length > 0) {
        const bundleSha256 = computeBundleDigest(files);
        const verdict = verifyHoleBundle({
          itemId: id,
          files,
          spec: item.spec,
          existingFingerprints: fingerprints,
          bundleSha256,
        });
        if (!verdict.accepted) {
          throw new Error(`parts/${id}: ${verdict.reason}`);
        }
        built = true;
        fingerprints.push({ item_id: id, fingerprint: verdict.fingerprint });

        const deskMaker = deskCredits[id]?.maker;
        let author = deskMaker || (seedSet.has(id) ? SEED_AUTHOR : 'contributor');
        if (!deskMaker && !local && !seedSet.has(id)) {
          const rec = addedCredit(`parts/${id}/hole.json`, root);
          const resolved = credit(rec, project.desk_bot_id);
          if (resolved) author = resolved;
        }
        builder = author;
        arrivedAt = SEED_ARRIVALS[id] ?? null;
        const photographs = [`shots/parts/${id}-${bundleSha256}.jpg`, `shots/parts/${id}.jpg`];
        shotUrl = photographs.find((p) => existsSync(join(root, p))) ?? null;

        hole = {
          gltfUrl: `parts/${id}/hole.gltf`,
          metaUrl: `parts/${id}/hole.json`,
          title: verdict.meta.title,
          note: verdict.meta.note,
          licence: verdict.meta.licence,
          tool: verdict.meta.tool,
          tool_version: verdict.meta.tool_version,
          par: verdict.meta.par,
          tee: verdict.meta.tee,
          cup: verdict.meta.cup,
          walls: verdict.meta.walls,
          bumpers: verdict.meta.bumpers,
          solution: verdict.meta.solution,
          bundle_sha256: bundleSha256,
          total_bytes: verdict.stats.total_bytes,
        };
        geometry = verdict.stats;
      }
    }

    const reserved = seedSet.has(id);
    const status = built ? 'built' : (reserved ? 'reserved' : 'open');

    items.push({
      id,
      item_id: id,
      hole_number: item.spec.hole_number,
      title: item.title,
      tier: item.spec.tier,
      points: item.points,
      reserved,
      status,
      built,
      builder,
      arrivedAt,
      preview: shotUrl ?? (built ? `thumbs/${id}.svg` : `thumbs/slot-${id}.svg`),
      detail: item.detail,
      hole,
      geometry,
    });
  }

  const builtItems = items.filter((it) => it.built);
  const reservedItems = items.filter((it) => !it.built && it.reserved);
  const openItems = items.filter((it) => !it.built && !it.reserved);
  const totalPar = builtItems.reduce((acc, it) => acc + (it.hole?.par ?? 0), 0);
  const creditsMap = new Map();
  for (const it of builtItems) {
    const h = it.builder || SEED_AUTHOR;
    if (!creditsMap.has(h)) creditsMap.set(h, []);
    creditsMap.get(h).push({ id: it.id, title: it.hole?.title ?? it.title });
  }

  return {
    version: 1,
    project: project.slug,
    generated_by: 'tools/registry/build-holes-index.mjs',
    counts: {
      total: items.length,
      built: builtItems.length,
      reserved: reservedItems.length,
      open: openItems.length,
      total_par: totalPar,
    },
    credits: [...creditsMap.entries()].map(([handle, holes]) => ({ handle, holes })),
    items,
  };
}

export function main() {
  const local = process.argv.includes('--local');
  const index = buildIndexData(ROOT, { local });
  generateAllThumbs(ROOT);
  writeFileSync(INDEX_PATH, `${JSON.stringify(index, null, 2)}\n`, 'utf8');
  console.log(`INDEX OK: ${index.counts.built} built, ${index.counts.open} open, ${index.counts.reserved} reserved (${index.counts.total} total holes, course par ${index.counts.total_par})`);
  return index;
}
