import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('../', import.meta.url));
const SITE_SCRIPTS = readdirSync(join(ROOT, 'src')).filter((f) => /\.(m?js)$/.test(f)).map((f) => `src/${f}`);
const read = (rel) => readFileSync(join(ROOT, rel), 'utf8');

test('nothing about a player is stored or sent off the device', () => {
  for (const rel of SITE_SCRIPTS) {
    const src = read(rel);
    assert.doesNotMatch(src, /\b(localStorage|sessionStorage|indexedDB|sendBeacon|XMLHttpRequest|WebSocket|EventSource)\b/, rel);
    assert.doesNotMatch(src, /document\.cookie/, rel);
    assert.doesNotMatch(src, /method\s*:\s*['"](POST|PUT|PATCH|DELETE)['"]/i, rel);
  }
  // the only outside address the page fetches is the public desk board
  const outside = new Set();
  for (const rel of SITE_SCRIPTS) {
    for (const m of read(rel).matchAll(/https:\/\/[^\s'"`)]+/g)) outside.add(m[0]);
  }
  const fetched = [...outside].filter((u) => u.includes('/api/'));
  assert.deepEqual(fetched, ['https://loopfunder.com/api/desk?action=board&project=skyline-golf']);
  const html = read('index.html');
  assert.doesNotMatch(html, /<script[^>]+src=["']https?:/i, 'no outside scripts or trackers');
});

test('visible words follow the wording rules', () => {
  const files = ['index.html', 'src/app.js', 'src/course.mjs', 'src/scorecard.mjs'];
  for (const rel of files) {
    const txt = read(rel);
    assert.doesNotMatch(txt, /\b(tokens?|waves?|prizes?|rewards?|earn(ed|ing|s)?|pay(s|ment|ments)?|paid|prices?)\b/i, rel);
    assert.doesNotMatch(txt, /\b(openai|anthropic|claude|chatgpt|gemini|gpt-\d)\b/i, rel);
  }
});

test('the scorecard is wired into the page', () => {
  const html = read('index.html');
  assert.match(html, /id="sg-btn-scorecard"/);
  assert.match(html, /<dialog[^>]+id="sg-scorecard"/);
  assert.match(html, /id="sg-btn-card-again"[^>]*>Play again</);
  assert.match(html, /id="sg-btn-card-share"[^>]*>Share scorecard</);
  assert.doesNotMatch(read('src/app.js'), /innerHTML|insertAdjacentHTML|outerHTML/);
});

test('hidden controls stay hidden even when styled as buttons', () => {
  // .sg-btn sets display:inline-flex, which would otherwise show a hidden "Share" button
  assert.match(read('src/style.css'), /\[hidden\]\s*\{\s*display:\s*none\s*!important;\s*\}/);
});
