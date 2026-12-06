import assert from 'node:assert/strict';
import test from 'node:test';
import {
  cardFromSearch, cardLink, createRound, decodeCard, drawScorecard, encodeCard, scorecardRows, SITE_ADDRESS,
} from '../src/scorecard.mjs';

const PLAY = [
  { id: 'h004', position: 1, name: 'Skylight Chevron Run', maker: '~census-lark', hole: { par: 2 } },
  { id: 'h005', position: 2, name: 'Cedar Pergola Alley', maker: '~census-lark', hole: { par: 3 } },
  { id: 'h006', position: 3, name: 'Copper Lantern Bend', maker: '~census-lark', hole: { par: 2 } },
  { id: 'h007', position: 4, name: 'Chimney Stack Chicane', maker: '~rooftop-architect', hole: { par: 3 } },
  { id: 'h008', position: 5, name: 'Greenhouse Glass Gate', maker: '~rooftop-architect', hole: { par: 2 } },
];
const ORDER = PLAY.map((h) => h.id);

test('a card encodes strokes per hole id compactly, in play order', () => {
  const scores = new Map([['h005', 3], ['h004', 2], ['h008', 12]]);
  assert.equal(encodeCard(scores, ORDER), '4-2.5-3.8-12');
  assert.equal(encodeCard(new Map(), ORDER), '');
});

test('a valid card decodes to the same strokes', () => {
  assert.deepEqual([...decodeCard('4-2.5-3.8-12')], [['h004', 2], ['h005', 3], ['h008', 12]]);
  assert.deepEqual([...decodeCard('18-1')], [['h018', 1]]);
});

test('a card is validated strictly', () => {
  const bad = [
    '', 'abc', '4', '4-', '4-0', '0-2', '4-2.4-3', '4-2.', '.4-2', '4-100', '100-2', '04-2', '4-02',
    '4-2,5-3', '4-2..5-3', '4-2 5-3', '<b>4-2</b>', '4-2&x=1', '٤-2', '4-2\n',
    Array.from({ length: 19 }, (_, i) => `${i + 1}-2`).join('.'),
    null, undefined, 42,
  ];
  for (const value of bad) assert.equal(decodeCard(value), null, `should reject ${JSON.stringify(value)}`);
});

test('the card is read from the page address', () => {
  assert.deepEqual(cardFromSearch(''), { status: 'none', scores: null });
  assert.deepEqual(cardFromSearch('?spell=abc'), { status: 'none', scores: null });
  const ok = cardFromSearch('?card=4-2.5-3');
  assert.equal(ok.status, 'ok');
  assert.deepEqual([...ok.scores], [['h004', 2], ['h005', 3]]);
  assert.equal(cardFromSearch('?card=4-2%3Cscript%3E').status, 'invalid');
  assert.equal(cardFromSearch('?card=4-2&card=5-3').status, 'invalid');
  assert.equal(cardFromSearch('?card=').status, 'invalid');
});

test('a share link holds the card and nothing else', () => {
  const scores = new Map([['h004', 2], ['h005', 3]]);
  const link = cardLink('https://loopfunder.github.io/skyline-golf/?x=1&card=9-9#h006', scores, ORDER);
  assert.equal(link, 'https://loopfunder.github.io/skyline-golf/?card=4-2.5-3');
  const back = cardFromSearch(new URL(link).search);
  assert.deepEqual([...back.scores], [...scores]);
});

test('scorecard rows give each hole name, maker and strokes, plus the total', () => {
  const card = scorecardRows(PLAY, new Map([['h004', 2], ['h006', 4], ['h010', 3]]));
  assert.equal(card.rows.length, 5);
  assert.deepEqual(card.rows[0], { id: 'h004', position: 1, name: 'Skylight Chevron Run', maker: '~census-lark', par: 2, strokes: 2 });
  assert.equal(card.rows[1].strokes, null);
  assert.equal(card.total, 6);
  assert.equal(card.played, 2);
  assert.equal(card.parPlayed, 4);
  assert.equal(card.leftOut, 1, 'h010 is not on the course and is left out');
});

function fakeContext() {
  const texts = [];
  const noop = () => {};
  return {
    texts,
    canvas: { width: 0, height: 0 },
    fillText(text) { texts.push(String(text)); },
    measureText(text) { return { width: String(text).length * 8 }; },
    fillRect: noop, strokeRect: noop, beginPath: noop, moveTo: noop, lineTo: noop, stroke: noop, arc: noop, fill: noop,
    save: noop, restore: noop, setTransform: noop,
  };
}

test('the scorecard picture names every hole, every maker, the total and the site address', () => {
  const card = scorecardRows(PLAY, new Map([['h004', 2], ['h005', 3]]));
  const ctx = fakeContext();
  const size = drawScorecard(ctx, card);
  assert.ok(size.width >= 600 && size.height >= 300);
  const all = ctx.texts.join('\n');
  for (const h of PLAY) {
    assert.ok(all.includes(h.name), `names ${h.name}`);
    assert.ok(all.includes(h.maker), `names maker ${h.maker}`);
  }
  assert.ok(ctx.texts.some((t) => /^Total\b.*\b5 strokes\b/.test(t)), 'total strokes drawn');
  assert.ok(all.includes(SITE_ADDRESS));
  assert.equal(SITE_ADDRESS, 'loopfunder.github.io/skyline-golf');
});

test('a round counts strokes, keeps the best per hole, and ignores the witness shot', () => {
  const round = createRound();
  round.start('h004');
  round.stroke({ isDemo: false });
  round.stroke({ isDemo: false });
  assert.equal(round.strokes, 2);
  assert.deepEqual(round.sink(), { counted: true, strokes: 2 });
  assert.equal(round.scores.get('h004'), 2);

  round.start('h004');
  round.stroke({ isDemo: false });
  round.stroke({ isDemo: false });
  round.stroke({ isDemo: false });
  round.sink();
  assert.equal(round.scores.get('h004'), 2, 'keeps the best');

  round.start('h005');
  round.stroke({ isDemo: true });
  assert.deepEqual(round.sink(), { counted: false, strokes: 1 });
  assert.equal(round.scores.has('h005'), false);

  round.reset();
  assert.equal(round.scores.size, 0);
  assert.equal(round.strokes, 0);
});
