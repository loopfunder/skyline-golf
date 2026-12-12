import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import {
  buildCourse, courseCountsText, DESK_BOARD_URL, holeName, holeNumberFromId, holePositionLabel,
  resolveHashTarget, unbuiltHoleNotice,
} from '../src/course.mjs';

const ROOT = fileURLToPath(new URL('../', import.meta.url));
const localIndex = JSON.parse(readFileSync(join(ROOT, 'parts/index.json'), 'utf8'));

const NAMES = {
  h001: 'Terrace Straightaway', h002: 'Brick Arch Dogleg', h003: 'Rooftop Garden Loop',
  h004: 'Skylight Chevron Run', h005: 'Cedar Pergola Alley', h006: 'Copper Lantern Bend',
  h007: 'Chimney Stack Chicane', h008: 'Greenhouse Glass Gate', h009: 'Water Tower Split',
  h010: 'Pinball Courtyard', h011: 'Terracotta Switchback', h012: 'Penthouse Balcony Ricochet',
  h013: 'Clocktower Gatehouse', h014: 'Solarium Diamond', h015: 'Skybridge Crossing',
  h016: 'Observatory Dome Spiral', h017: 'Grand Pavilion Labyrinth', h018: 'Skyline Finale Crown',
};
const MAKERS = { h004: '~census-lark', h005: '~census-lark', h006: '~census-lark', h007: '~rooftop-architect', h008: '~rooftop-architect' };

// Shaped like https://loopfunder.com/api/desk?action=board&project=skyline-golf on 2026-12-06.
function boardItem(id, merged, by) {
  const n = holeNumberFromId(id);
  const item = { item_id: id, title: `Hole ${n} — ${NAMES[id]}`, state: merged ? 'merged' : 'open', detail: { tier: 'starter' } };
  if (merged) { item.by = by; item.makers = [by]; item.slot_path = `parts/${id}`; }
  return item;
}
function liveBoard() {
  const ids = Object.keys(NAMES).filter((id) => holeNumberFromId(id) >= 4);
  return { project: { slug: 'skyline-golf' }, items: ids.map((id) => boardItem(id, Boolean(MAKERS[id]), MAKERS[id])) };
}
function holeData(id) {
  return { title: NAMES[id], licence: 'CC0-1.0', note: '', par: 3, tee: [0, 6], cup: [0, -6], walls: [], bumpers: [], solution: [], gltfUrl: `parts/${id}/hole.gltf`, metaUrl: `parts/${id}/hole.json` };
}

test('hole ids and desk titles map to numbers and names', () => {
  assert.equal(holeNumberFromId('h004'), 4);
  assert.equal(holeNumberFromId('h018'), 18);
  assert.equal(holeNumberFromId('h4'), null);
  assert.equal(holeNumberFromId('x004'), null);
  assert.equal(holeNumberFromId('h000'), null);
  assert.equal(holeName('Hole 4 — Skylight Chevron Run'), 'Skylight Chevron Run');
  assert.equal(holeName('Hole 12 - Penthouse Balcony Ricochet'), 'Penthouse Balcony Ricochet');
  assert.equal(holeName('Skylight Chevron Run'), 'Skylight Chevron Run');
});

test('slots and built holes come from the desk, not from the site index', () => {
  const course = buildCourse(liveBoard(), localIndex);
  assert.deepEqual(course.counts, { slots: 15, built: 5 });
  assert.equal(courseCountsText(course.counts), '5 of 15 holes built');
  assert.equal(course.slots.length, 15);
  assert.equal(course.source, 'desk');
  // the site index still lists 18 slots; the desk wins
  assert.equal(localIndex.items.length, 18);
});

test('play order is the built holes in hole-number order, with position labels', () => {
  const board = liveBoard();
  board.items.reverse();
  const course = buildCourse(board, localIndex);
  assert.deepEqual(course.play.map((h) => h.id), ['h004', 'h005', 'h006', 'h007', 'h008']);
  const second = course.play[1];
  assert.equal(second.position, 2);
  assert.equal(holePositionLabel(second.position, course.play.length), 'Hole 2 of 5');
  assert.equal(second.name, 'Cedar Pergola Alley');
  assert.equal(second.maker, '~census-lark');
  assert.equal(second.hole.gltfUrl, 'parts/h005/hole.gltf');
  assert.equal(typeof second.hole.par, 'number');
});

test('new holes 1, 2, 3 and 9 are picked up from the desk with no code change', () => {
  const board = liveBoard();
  for (const id of ['h001', 'h002', 'h003']) board.items.push(boardItem(id, true, '~new-builder'));
  board.items.find((it) => it.item_id === 'h009').state = 'merged';
  board.items.find((it) => it.item_id === 'h009').by = '~another-builder';
  const index = structuredClone(localIndex);
  for (const id of ['h001', 'h002', 'h003', 'h009']) {
    const it = index.items.find((x) => x.id === id);
    it.built = true;
    it.hole = holeData(id);
  }
  const course = buildCourse(board, index);
  assert.deepEqual(course.play.map((h) => h.id), ['h001', 'h002', 'h003', 'h004', 'h005', 'h006', 'h007', 'h008', 'h009']);
  assert.deepEqual(course.counts, { slots: 18, built: 9 });
  assert.equal(holePositionLabel(course.play[0].position, course.play.length), 'Hole 1 of 9');
  assert.equal(course.play[0].name, 'Terrace Straightaway');
  assert.equal(course.play[8].maker, '~another-builder');
});

test('a hole merged on the desk but not yet published on the site is listed but not played', () => {
  const board = liveBoard();
  const it = board.items.find((x) => x.item_id === 'h013');
  it.state = 'merged';
  it.by = '~another-builder';
  // Simulate a publication delay without depending on which holes have shipped.
  const index = structuredClone(localIndex);
  const pending = index.items.find((row) => row.id === it.item_id);
  pending.built = false;
  delete pending.hole;
  const course = buildCourse(board, index);
  assert.deepEqual(course.counts, { slots: 15, built: 6 });
  assert.equal(course.play.length, 5);
  const slot = course.slots.find((s) => s.id === 'h013');
  assert.equal(slot.built, true);
  assert.equal(slot.playable, false);
  assert.equal(slot.maker, '~another-builder');
  pending.built = true;
  pending.hole = holeData(it.item_id);
  const published = buildCourse(board, index);
  assert.equal(published.play.length, 6);
  assert.equal(published.play.at(-1).id, it.item_id);
  assert.equal(published.play.at(-1).maker, slot.maker);
});

test('the desk maker wins over the site index builder, and every built hole names one', () => {
  const index = structuredClone(localIndex);
  index.items.find((x) => x.id === 'h004').builder = '~stale-name';
  const course = buildCourse(liveBoard(), index);
  assert.equal(course.play[0].maker, '~census-lark');
  for (const h of course.play) assert.match(h.maker, /^~/);
});

test('malformed desk items are ignored', () => {
  const board = liveBoard();
  board.items.push({ item_id: '../etc', state: 'merged', title: 'x', by: '~x' });
  board.items.push({ item_id: 'h004', state: 'merged', title: 'duplicate', by: '~dup' });
  board.items.push(null);
  const course = buildCourse(board, localIndex);
  assert.deepEqual(course.counts, { slots: 15, built: 5 });
  assert.equal(course.play[0].maker, '~census-lark');
});

test('without the desk the published holes still play, and no count is shown', () => {
  const course = buildCourse(null, localIndex);
  assert.equal(course.source, 'site');
  assert.equal(course.counts, null);
  assert.equal(courseCountsText(course.counts), '');
  const expectedBuilt = localIndex.items.filter((it) => it.built).map((it) => it.id);
  assert.deepEqual(course.play.map((h) => h.id), expectedBuilt);
  assert.equal(course.play[0].maker, '~census-lark');
});

test('unbuilt hole anchors (#h001 reserved and #h013 open) resolve to a clear not-built-yet notice', () => {
  const course = buildCourse(liveBoard(), localIndex);

  const playable = resolveHashTarget('#h005', course, localIndex);
  assert.equal(playable.kind, 'playable');
  assert.equal(playable.playIndex, 1);

  const reservedTarget = resolveHashTarget('#h001', course, localIndex);
  assert.equal(reservedTarget.kind, 'unbuilt');
  assert.equal(reservedTarget.number, 1);
  assert.equal(reservedTarget.reserved, true);
  const reservedNotice = unbuiltHoleNotice(reservedTarget);
  assert.match(reservedNotice.title, /Hole 1 not built yet/i);
  assert.match(reservedNotice.message, /reserved founding slot/i);
  assert.match(reservedNotice.status, /not built yet/i);

  const openTarget = resolveHashTarget('#h013', course, localIndex);
  assert.equal(openTarget.kind, 'unbuilt');
  assert.equal(openTarget.number, 13);
  assert.equal(openTarget.reserved, false);
  assert.equal(openTarget.open, true);
  const openNotice = unbuiltHoleNotice(openTarget);
  assert.match(openNotice.title, /Hole 13 not built yet/i);
  assert.match(openNotice.message, /not built yet/i);
  assert.match(openNotice.status, /not built yet/i);

  assert.equal(resolveHashTarget('', course, localIndex).kind, 'default');
  assert.equal(resolveHashTarget('#not-a-hole', course, localIndex).kind, 'default');

  const html = readFileSync(join(ROOT, 'index.html'), 'utf8');
  assert.match(html, /id="sg-unbuilt"/);
  assert.match(html, /id="sg-btn-play-built"/);
});

test('the desk is read with one plain GET that carries nothing about the player', () => {
  assert.equal(DESK_BOARD_URL, 'https://loopfunder.com/api/desk?action=board&project=skyline-golf');
});

test('the page carries no typed hole counts or placeholder hole', () => {
  const html = readFileSync(join(ROOT, 'index.html'), 'utf8');
  assert.doesNotMatch(html, /\b18\b/);
  assert.doesNotMatch(html, /Terrace Straightaway|~skyline-seed|Hole 1 · Par 2/);
  const appJs = readFileSync(join(ROOT, 'src/app.js'), 'utf8');
  assert.doesNotMatch(appJs, /index\.counts/);
});
