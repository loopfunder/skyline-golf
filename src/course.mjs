// The course as the Loopfunder desk sees it: which hole slots exist, which are built, who built
// them, and the order they are played in. Pure functions, so the page and the tests share them.
//
// The desk board is the one source for slots, built holes and makers. The site's own
// parts/index.json (rebuilt by the publish workflow on every merge) only supplies each built
// hole's playable data (par, tee, cup, walls, model URL), because those files are served here.

export const DESK_BOARD_URL = 'https://loopfunder.com/api/desk?action=board&project=skyline-golf';

const HOLE_ID = /^h(\d{3})$/;

export function holeNumberFromId(id) {
  const m = HOLE_ID.exec(typeof id === 'string' ? id : '');
  if (!m) return null;
  const n = Number(m[1]);
  return n >= 1 ? n : null;
}

export function holeIdFromNumber(n) {
  return `h${String(n).padStart(3, '0')}`;
}

// "Hole 4 — Skylight Chevron Run" is the slot title; the hole's own name is the part after the dash.
export function holeName(title) {
  const text = typeof title === 'string' ? title.trim() : '';
  return text.replace(/^Hole\s+\d+\s*[—–-]\s*/, '');
}

export function holePositionLabel(position, total) {
  return `Hole ${position} of ${total}`;
}

export function courseCountsText(counts) {
  if (!counts) return '';
  return `${counts.built} of ${counts.slots} holes built`;
}

function cleanMaker(value) {
  return typeof value === 'string' && value.trim() ? value.trim() : null;
}

function localHoles(localIndex) {
  const map = new Map();
  for (const it of Array.isArray(localIndex?.items) ? localIndex.items : []) {
    if (!it || holeNumberFromId(it.id) === null) continue;
    map.set(it.id, it);
  }
  return map;
}

function playableHole(local) {
  const h = local?.hole;
  if (!local?.built || !h || typeof h.gltfUrl !== 'string' || !Number.isFinite(h.par)) return null;
  if (!Array.isArray(h.tee) || !Array.isArray(h.cup)) return null;
  return h;
}

function finish(slots, counts, source) {
  slots.sort((a, b) => a.number - b.number);
  const play = slots.filter((s) => s.playable).map((s, i) => ({ ...s, position: i + 1 }));
  const byId = new Map(play.map((p) => [p.id, p]));
  for (const s of slots) s.position = byId.get(s.id)?.position ?? null;
  return { source, counts, slots, play };
}

// board: the JSON from DESK_BOARD_URL, or null when the desk could not be reached.
// localIndex: this site's parts/index.json.
export function buildCourse(board, localIndex) {
  const local = localHoles(localIndex);

  if (!board || !Array.isArray(board.items)) {
    // Desk unreachable: play what this site has published, show no counts.
    const slots = [];
    for (const [id, it] of local) {
      const hole = playableHole(it);
      if (!hole) continue;
      slots.push({
        id, number: holeNumberFromId(id), name: hole.title || holeName(it.title), maker: cleanMaker(it.builder),
        tier: it.tier ?? null, built: true, playable: true, hole,
      });
    }
    return finish(slots, null, 'site');
  }

  const slots = [];
  const seen = new Set();
  for (const it of board.items) {
    const id = it?.item_id;
    const number = holeNumberFromId(id);
    if (number === null || seen.has(id)) continue;
    seen.add(id);
    const built = it.state === 'merged';
    const maker = built ? (cleanMaker(it.by) ?? cleanMaker(Array.isArray(it.makers) ? it.makers[0] : null)) : null;
    const hole = built ? playableHole(local.get(id)) : null;
    slots.push({
      id, number, name: holeName(it.title) || hole?.title || `Hole ${number}`, maker,
      tier: it.detail?.tier ?? null, built, playable: Boolean(hole), hole,
    });
  }
  const counts = { slots: slots.length, built: slots.filter((s) => s.built).length };
  return finish(slots, counts, 'desk');
}
