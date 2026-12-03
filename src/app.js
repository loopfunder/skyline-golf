// Main browser entrypoint for Skyline Rooftop Mini-Golf.
import { createGolfAudio } from './audio.js';
import { createGolfGame3D } from './game3d.js';

const $ = (id) => document.getElementById(id);

function scoreWord(strokes, par) {
  if (strokes === 1) return 'Hole in one';
  const diff = strokes - par;
  if (diff <= -2) return 'Eagle';
  if (diff === -1) return 'Birdie';
  if (diff === 0) return 'Par';
  if (diff === 1) return 'Bogey';
  if (diff === 2) return 'Double bogey';
  return `${strokes} strokes`;
}

async function init() {
  const res = await fetch('parts/index.json');
  const index = await res.json();
  const builtHoles = index.items.filter((it) => it.built);

  $('sg-counts').textContent = `${index.counts.built} of ${index.counts.total} holes built · Par ${index.counts.total_par}`;

  const audio = createGolfAudio();
  const scores = new Map();
  let activeIndex = 0;
  let currentStrokes = 0;

  function updateScoreHud() {
    const item = builtHoles[activeIndex];
    $('sg-strokes').textContent = String(currentStrokes);
    $('sg-par').textContent = String(item?.hole?.par ?? 0);
    let total = 0;
    for (const v of scores.values()) total += v;
    $('sg-total-score').textContent = String(total);
  }

  const game = createGolfGame3D({
    host: $('sg-canvas-host'),
    audio,
    onStroke() {
      currentStrokes++;
      updateScoreHud();
    },
    onSink() {
      const item = builtHoles[activeIndex];
      const par = item.hole.par;
      const prev = scores.get(item.id);
      if (prev === undefined || currentStrokes < prev) {
        scores.set(item.id, currentStrokes);
      }
      updateScoreHud();
      renderStrip();
      $('sg-banner-kicker').textContent = `Hole ${item.hole_number} complete`;
      $('sg-banner-title').textContent = scoreWord(currentStrokes, par);
      const bannerSub = $('sg-banner-sub');
      bannerSub.textContent = '';
      bannerSub.append(document.createTextNode(`Finished in ${currentStrokes} stroke${currentStrokes === 1 ? '' : 's'} (Par ${par}). Hole built by `));
      const bLink = document.createElement('a');
      bLink.href = `https://loopfunder.com/help-build/skyline-golf/by/${encodeURIComponent(item.builder)}`;
      bLink.target = '_blank';
      bLink.rel = 'noopener noreferrer';
      bLink.textContent = item.builder;
      bannerSub.append(bLink, document.createTextNode('.'));
      $('sg-banner').hidden = false;
      $('sg-status').textContent = `Sunk in ${currentStrokes} stroke${currentStrokes === 1 ? '' : 's'}.`;
    },
    onStatus(msg) {
      $('sg-status').textContent = msg;
    },
    onPower(ratio) {
      $('sg-power-fill').style.width = `${Math.round(ratio * 100)}%`;
    },
  });

  // Expose tiny test/screenshot hook on window for headless verification
  window.__skylineGolf = { game, selectHoleById: (id) => {
    const idx = builtHoles.findIndex((h) => h.id === id);
    if (idx >= 0) selectHole(idx);
  } };

  async function selectHole(idx) {
    if (idx < 0 || idx >= builtHoles.length) return;
    activeIndex = idx;
    currentStrokes = 0;
    $('sg-banner').hidden = true;
    const item = builtHoles[idx];
    $('sg-hole-eyebrow').textContent = `Hole ${item.hole_number} · Par ${item.hole.par}`;
    $('sg-hole-title').textContent = item.hole.title;
    const creditEl = $('sg-hole-credit');
    creditEl.textContent = '';
    creditEl.append(document.createTextNode('Built by '));
    const cLink = document.createElement('a');
    cLink.href = `https://loopfunder.com/help-build/skyline-golf/by/${encodeURIComponent(item.builder)}`;
    cLink.target = '_blank';
    cLink.rel = 'noopener noreferrer';
    cLink.textContent = item.builder;
    creditEl.append(cLink, document.createTextNode(` · ${item.hole.licence}`));
    $('sg-hole-note').textContent = item.hole.note;
    updateScoreHud();
    renderStrip();
    await game.loadHole(item);
    window.history.replaceState(null, '', `#${item.id}`);
  }

  function renderStrip() {
    const strip = $('sg-holes-strip');
    strip.textContent = '';
    for (const item of index.items) {
      const btn = document.createElement(item.built ? 'button' : 'a');
      btn.className = 'sg-hole-card';
      btn.dataset.built = String(item.built);
      if (item.built) {
        btn.type = 'button';
        const bIdx = builtHoles.findIndex((h) => h.id === item.id);
        btn.dataset.active = String(bIdx === activeIndex);
        btn.addEventListener('click', () => selectHole(bIdx));
      } else {
        btn.href = `https://loopfunder.com/help-build/skyline-golf`;
        btn.target = '_blank';
        btn.rel = 'noopener';
      }
      const img = document.createElement('img');
      img.src = item.preview;
      img.alt = item.title;
      img.loading = 'lazy';
      btn.appendChild(img);

      const meta = document.createElement('div');
      meta.className = 'sg-hole-meta';
      const title = document.createElement('strong');
      title.textContent = item.title;
      const sub = document.createElement('span');
      if (item.built) {
        const best = scores.get(item.id);
        sub.textContent = `Par ${item.hole.par} · ${item.builder}${best ? ` · Best ${best}` : ''}`;
      } else {
        sub.textContent = `Open slot (${item.tier}) · Claim on Loopfunder`;
      }
      meta.appendChild(title);
      meta.appendChild(sub);
      btn.appendChild(meta);
      strip.appendChild(btn);
    }
  }

  $('sg-btn-reset').addEventListener('click', () => {
    currentStrokes = 0;
    updateScoreHud();
    $('sg-banner').hidden = true;
    game.resetBall();
  });

  $('sg-btn-camera').addEventListener('click', () => {
    const mode = game.cycleCameraMode();
    const labels = { follow: 'View: Follow', overhead: 'View: Overhead', orbit: 'View: Orbit' };
    $('sg-btn-camera').textContent = labels[mode];
  });

  $('sg-btn-demo').addEventListener('click', () => {
    currentStrokes = 0;
    updateScoreHud();
    $('sg-banner').hidden = true;
    game.playWitnessDemo();
  });

  $('sg-btn-mute').addEventListener('click', () => {
    const next = !audio.isMuted();
    audio.setMuted(next);
    $('sg-btn-mute').textContent = next ? 'Sound: Off' : 'Sound: On';
  });

  $('sg-btn-replay').addEventListener('click', () => selectHole(activeIndex));
  $('sg-btn-next').addEventListener('click', () => selectHole((activeIndex + 1) % builtHoles.length));

  const hashId = window.location.hash.replace(/^#/, '');
  const initial = Math.max(0, builtHoles.findIndex((h) => h.id === hashId));
  await selectHole(initial);
}

init().catch((err) => {
  const status = $('sg-status');
  if (status) status.textContent = `Could not load course: ${err.message}`;
});
