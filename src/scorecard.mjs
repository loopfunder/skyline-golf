// Scorecard: the round's strokes, the shareable ?card= link and the picture drawn on a canvas.
// Pure functions (the picture takes any 2D context), so the page and the tests share them.
// Nothing here stores or sends anything; the link holds only hole numbers and strokes.

import { holeIdFromNumber, holeNumberFromId } from './course.mjs';

export const SITE_ADDRESS = 'loopfunder.github.io/skyline-golf';

const MAX_HOLES = 18;
const MAX_STROKES = 99;
// "4-2.5-3": hole number 1..99 (no leading zero), a dash, strokes 1..99, joined by dots.
const PAIR = '[1-9][0-9]?-[1-9][0-9]?';
const CARD = new RegExp(`^${PAIR}(?:\\.${PAIR}){0,${MAX_HOLES - 1}}$`);

export function encodeCard(scores, order) {
  const parts = [];
  for (const id of order) {
    const n = holeNumberFromId(id);
    const s = scores.get(id);
    if (n === null || n > 99 || !Number.isInteger(s) || s < 1) continue;
    parts.push(`${n}-${Math.min(s, MAX_STROKES)}`);
  }
  return parts.join('.');
}

export function decodeCard(value) {
  if (typeof value !== 'string' || !CARD.test(value)) return null;
  const scores = new Map();
  for (const pair of value.split('.')) {
    const [n, s] = pair.split('-').map(Number);
    const id = holeIdFromNumber(n);
    if (scores.has(id)) return null;
    scores.set(id, s);
  }
  return scores;
}

export function cardFromSearch(search) {
  const params = new URLSearchParams(search || '');
  const values = params.getAll('card');
  if (values.length === 0) return { status: 'none', scores: null };
  const scores = values.length === 1 ? decodeCard(values[0]) : null;
  return scores ? { status: 'ok', scores } : { status: 'invalid', scores: null };
}

export function cardLink(pageUrl, scores, order) {
  const url = new URL(pageUrl);
  url.search = '';
  url.hash = '';
  const card = encodeCard(scores, order);
  if (card) url.search = `?card=${card}`;
  return url.toString();
}

export function scorecardRows(play, scores) {
  const rows = play.map((h) => ({
    id: h.id,
    position: h.position,
    name: h.name,
    maker: h.maker,
    par: h.hole?.par ?? null,
    strokes: scores.has(h.id) ? scores.get(h.id) : null,
  }));
  const done = rows.filter((r) => r.strokes !== null);
  const onCourse = new Set(rows.map((r) => r.id));
  return {
    rows,
    total: done.reduce((t, r) => t + r.strokes, 0),
    played: done.length,
    parPlayed: done.reduce((t, r) => t + (r.par ?? 0), 0),
    leftOut: [...scores.keys()].filter((id) => !onCourse.has(id)).length,
  };
}

export function summaryLine(card) {
  const holes = card.rows.length;
  if (card.played === 0) return `No holes played yet (${holes} on the course)`;
  return `Total ${card.total} strokes · ${card.played} of ${holes} holes played · par ${card.parPlayed}`;
}

function fitText(ctx, text, maxWidth) {
  const s = String(text ?? '');
  if (ctx.measureText(s).width <= maxWidth) return s;
  let cut = s;
  while (cut.length > 1 && ctx.measureText(`${cut}…`).width > maxWidth) cut = cut.slice(0, -1);
  return `${cut}…`;
}

// Draws the card on a 2D context and returns the size it used. Contributor text is drawn as
// plain canvas text (never parsed as markup).
export function drawScorecard(ctx, card, { scale = 1 } = {}) {
  const width = 720;
  const rowH = 44;
  const top = 132;
  const height = top + Math.max(card.rows.length, 1) * rowH + 108;
  ctx.canvas.width = Math.round(width * scale);
  ctx.canvas.height = Math.round(height * scale);
  if (ctx.setTransform) ctx.setTransform(scale, 0, 0, scale, 0, 0);

  ctx.fillStyle = '#0f1621';
  ctx.fillRect(0, 0, width, height);
  ctx.fillStyle = '#eab95c';
  ctx.fillRect(0, 0, width, 6);

  ctx.textBaseline = 'alphabetic';
  ctx.fillStyle = '#eab95c';
  ctx.font = '700 13px system-ui, sans-serif';
  ctx.fillText('SCORECARD', 32, 44);
  ctx.fillStyle = '#f3f6fa';
  ctx.font = '700 26px system-ui, sans-serif';
  ctx.fillText('Skyline Rooftop Mini-Golf', 32, 78);

  ctx.fillStyle = '#aeb9c9';
  ctx.font = '600 12px system-ui, sans-serif';
  const cols = { pos: 32, name: 72, maker: 372, par: 590, strokes: 650 };
  ctx.fillText('HOLE', cols.pos, top - 16);
  ctx.fillText('NAME', cols.name, top - 16);
  ctx.fillText('BUILT BY', cols.maker, top - 16);
  ctx.fillText('PAR', cols.par, top - 16);
  ctx.fillText('STROKES', cols.strokes - 8, top - 16);

  card.rows.forEach((r, i) => {
    const y = top + i * rowH;
    if (i % 2 === 0) {
      ctx.fillStyle = 'rgba(255,255,255,0.05)';
      ctx.fillRect(20, y, width - 40, rowH);
    }
    const base = y + 28;
    ctx.fillStyle = '#eab95c';
    ctx.font = '700 16px system-ui, sans-serif';
    ctx.fillText(String(r.position), cols.pos, base);
    ctx.fillStyle = '#f3f6fa';
    ctx.font = '600 16px system-ui, sans-serif';
    ctx.fillText(fitText(ctx, r.name, cols.maker - cols.name - 16), cols.name, base);
    ctx.fillStyle = '#cfd8e5';
    ctx.font = '400 15px system-ui, sans-serif';
    ctx.fillText(fitText(ctx, r.maker ?? 'unknown', cols.par - cols.maker - 16), cols.maker, base);
    ctx.fillText(r.par === null ? '' : String(r.par), cols.par, base);
    ctx.fillStyle = '#f3f6fa';
    ctx.font = '700 16px system-ui, sans-serif';
    ctx.fillText(r.strokes === null ? '–' : String(r.strokes), cols.strokes, base);
  });

  const foot = top + Math.max(card.rows.length, 1) * rowH;
  ctx.fillStyle = 'rgba(242,224,186,0.25)';
  ctx.fillRect(20, foot + 8, width - 40, 1);
  ctx.fillStyle = '#f3f6fa';
  ctx.font = '700 18px system-ui, sans-serif';
  ctx.fillText(summaryLine(card), 32, foot + 44);
  ctx.fillStyle = '#aeb9c9';
  ctx.font = '400 14px system-ui, sans-serif';
  ctx.fillText(`Every hole built by the person named. Play the course: ${SITE_ADDRESS}`, 32, foot + 78);

  return { width, height };
}

// One round of play: strokes on the current hole and the best score per hole.
// A hole finished with the witness shot does not count.
export function createRound() {
  const scores = new Map();
  let holeId = null;
  let strokes = 0;
  let usedDemo = false;
  return {
    scores,
    get strokes() { return strokes; },
    get holeId() { return holeId; },
    start(id) {
      holeId = id;
      strokes = 0;
      usedDemo = false;
    },
    stroke({ isDemo = false } = {}) {
      strokes++;
      if (isDemo) usedDemo = true;
    },
    sink() {
      if (holeId === null || usedDemo) return { counted: false, strokes };
      const prev = scores.get(holeId);
      if (prev === undefined || strokes < prev) scores.set(holeId, strokes);
      return { counted: true, strokes };
    },
    reset() {
      scores.clear();
      strokes = 0;
      usedDemo = false;
    },
  };
}
