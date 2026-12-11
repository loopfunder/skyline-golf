// Main browser entrypoint for Skyline Rooftop Mini-Golf.
// Slots, built holes and makers come from the Loopfunder desk (src/course.mjs); each built hole's
// playable data comes from this site's parts/index.json. Scores stay in this tab: nothing about a
// player is stored or sent anywhere.
import { createGolfAudio } from './audio.js';
import {
  buildCourse, courseCountsText, DESK_BOARD_URL, holePositionLabel, resolveHashTarget, unbuiltHoleNotice,
} from './course.mjs';
import { createGolfGame3D } from './game3d.js';
import {
  cardFromSearch, cardLink, createRound, drawScorecard, scorecardRows, summaryLine,
} from './scorecard.mjs';

const $ = (id) => document.getElementById(id);
const BUILDER_PAGE = 'https://loopfunder.com/help-build/skyline-golf';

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

async function fetchJson(url, timeoutMs = 8000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, { signal: controller.signal, credentials: 'omit' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } finally {
    clearTimeout(timer);
  }
}

function makerLink(maker) {
  const a = document.createElement('a');
  a.href = `${BUILDER_PAGE}/by/${encodeURIComponent(maker)}`;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  a.textContent = maker;
  return a;
}

function blobFromDataUrl(dataUrl) {
  const [head, body] = dataUrl.split(',');
  const type = /data:([^;]+)/.exec(head)?.[1] || 'image/png';
  const bin = atob(body);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], { type });
}

async function init() {
  const [board, index] = await Promise.all([
    fetchJson(DESK_BOARD_URL).catch(() => null),
    fetchJson('parts/index.json').catch(() => null),
  ]);
  if (!board && !index) throw new Error('the course list did not load');
  const course = buildCourse(board, index);
  const play = course.play;
  const order = play.map((h) => h.id);
  const previews = new Map((index?.items ?? []).map((it) => [it.id, it.preview]));

  const countsEl = $('sg-counts');
  const countsText = courseCountsText(course.counts);
  countsEl.textContent = countsText;
  countsEl.hidden = !countsText;

  const audio = createGolfAudio();
  const round = createRound();
  let activeIndex = -1;
  let sharedScores = null;

  function updateScoreHud() {
    const item = play[activeIndex];
    $('sg-strokes').textContent = String(round.strokes);
    $('sg-par').textContent = item ? String(item.hole.par) : '–';
    let total = 0;
    for (const v of round.scores.values()) total += v;
    $('sg-total-score').textContent = String(total);
  }

  const lighting=document.getElementById('sg-btn-light');
  lighting?.addEventListener('click',()=>{
    const on=lighting.getAttribute('aria-pressed')!=='true';
    lighting.setAttribute('aria-pressed',String(on));
    lighting.textContent=on?'Sunset':'Blue hour';
    game.blueHour(on);
  });
  const game = createGolfGame3D({
    host: $('sg-canvas-host'),
    audio,
    onStroke(info) {
      round.stroke(info);
      updateScoreHud();
    },
    onSink() {
      const item = play[activeIndex];
      const { counted, strokes } = round.sink();
      updateScoreHud();
      renderStrip();
      const word = scoreWord(strokes, item.hole.par);
      const isLast = activeIndex === play.length - 1;
      $('sg-status').textContent = `Sunk in ${strokes} stroke${strokes === 1 ? '' : 's'}.`;
      if (isLast && counted) {
        openScorecard({ kicker: `Course complete · ${item.name}: ${word}` });
        return;
      }
      $('sg-banner-kicker').textContent = `${holePositionLabel(item.position, play.length)} complete`;
      $('sg-banner-title').textContent = counted ? word : 'Witness shot';
      const bannerSub = $('sg-banner-sub');
      bannerSub.textContent = '';
      bannerSub.append(document.createTextNode(counted
        ? `Finished in ${strokes} stroke${strokes === 1 ? '' : 's'} (Par ${item.hole.par}). ${item.name} was built by `
        : `The witness shot does not count on your card. ${item.name} was built by `));
      bannerSub.append(item.maker ? makerLink(item.maker) : document.createTextNode('an unnamed builder'));
      bannerSub.append(document.createTextNode('.'));
      $('sg-btn-next').textContent = isLast ? 'See scorecard' : 'Next hole';
      $('sg-banner').hidden = false;
    },
    onStatus(msg) {
      $('sg-status').textContent = msg;
    },
    onPower(ratio) {
      $('sg-power-fill').style.width = `${Math.round(ratio * 100)}%`;
    },
  });

  function showUnbuiltNotice(target) {
    const notice = unbuiltHoleNotice(target);
    if (!notice) return;
    $('sg-unbuilt-kicker').textContent = notice.kicker;
    $('sg-unbuilt-title').textContent = notice.title;
    $('sg-unbuilt-sub').textContent = notice.message;
    const playBuiltBtn = $('sg-btn-play-built');
    if (playBuiltBtn && play[0]) {
      playBuiltBtn.textContent = `Play ${play[0].name}`;
    }
    const buildLink = $('sg-btn-unbuilt-claim');
    if (buildLink) buildLink.hidden = !notice.showBuildLink;
    $('sg-unbuilt').hidden = false;
    $('sg-status').textContent = notice.status;
  }

  async function selectHole(idx, { updateHash = true } = {}) {
    if (idx < 0 || idx >= play.length) return;
    activeIndex = idx;
    $('sg-banner').hidden = true;
    if (updateHash) $('sg-unbuilt').hidden = true;
    const item = play[idx];
    round.start(item.id);
    $('sg-hole-eyebrow').textContent = `${holePositionLabel(item.position, play.length)} · Par ${item.hole.par}`;
    $('sg-hole-title').textContent = item.name;
    const creditEl = $('sg-hole-credit');
    creditEl.textContent = '';
    creditEl.append(document.createTextNode('Built by '));
    creditEl.append(item.maker ? makerLink(item.maker) : document.createTextNode('an unnamed builder'));
    if (item.hole.licence) creditEl.append(document.createTextNode(` · ${item.hole.licence}`));
    $('sg-hole-note').textContent = item.hole.note ?? '';
    updateScoreHud();
    renderStrip();
    if (updateHash) {
      window.history.replaceState(null, '', `${window.location.pathname}${window.location.search}#${item.id}`);
    }
    await game.loadHole(item);
  }

  function renderStrip() {
    const strip = $('sg-holes-strip');
    strip.textContent = '';
    for (const slot of course.slots) {
      let card;
      if (slot.playable) {
        card = document.createElement('button');
        card.type = 'button';
        card.dataset.active = String(slot.position - 1 === activeIndex);
        card.addEventListener('click', () => selectHole(slot.position - 1));
      } else if (slot.built) {
        card = document.createElement('div');
      } else {
        card = document.createElement('a');
        card.href = BUILDER_PAGE;
        card.target = '_blank';
        card.rel = 'noopener';
      }
      card.className = 'sg-hole-card';
      card.dataset.built = String(slot.built);
      const img = document.createElement('img');
      img.src = previews.get(slot.id) || `thumbs/slot-${slot.id}.svg`;
      img.alt = '';
      img.loading = 'lazy';
      img.addEventListener('error', () => { img.hidden = true; }, { once: true });
      card.appendChild(img);

      const meta = document.createElement('div');
      meta.className = 'sg-hole-meta';
      const title = document.createElement('strong');
      title.textContent = slot.name;
      const sub = document.createElement('span');
      if (slot.playable) {
        const best = round.scores.get(slot.id);
        sub.textContent = `${holePositionLabel(slot.position, play.length)} · Par ${slot.hole.par} · ${slot.maker ?? ''}${best ? ` · Best ${best}` : ''}`;
      } else if (slot.built) {
        sub.textContent = `Built by ${slot.maker ?? 'an unnamed builder'} · arriving on this page shortly`;
      } else {
        sub.textContent = `Open slot${slot.tier ? ` (${slot.tier})` : ''} · Build it on Loopfunder`;
      }
      meta.appendChild(title);
      meta.appendChild(sub);
      card.appendChild(meta);
      strip.appendChild(card);
    }
  }

  // Scorecard ------------------------------------------------------------------------------
  const dialog = $('sg-scorecard');
  let cardScores = round.scores;

  function openScorecard({ scores = round.scores, kicker = 'Scorecard', shared = false } = {}) {
    cardScores = scores;
    const card = scorecardRows(play, scores);
    $('sg-card-kicker').textContent = kicker;
    $('sg-card-title').textContent = shared ? 'A shared scorecard' : 'Your scorecard';
    const notes = [];
    if (shared) notes.push('Opened from a link. Hole names and makers are read from the desk now.');
    if (card.leftOut > 0) notes.push(`${card.leftOut} hole${card.leftOut === 1 ? ' in this card is' : 's in this card are'} not on the course now and ${card.leftOut === 1 ? 'is' : 'are'} left out.`);
    $('sg-card-note').textContent = notes.join(' ');
    $('sg-card-note').hidden = notes.length === 0;

    const body = $('sg-card-rows');
    body.textContent = '';
    for (const r of card.rows) {
      const tr = document.createElement('tr');
      const cells = [String(r.position), r.name, null, r.par === null ? '' : String(r.par), r.strokes === null ? '–' : String(r.strokes)];
      cells.forEach((text, i) => {
        const td = document.createElement('td');
        if (i === 2) td.append(r.maker ? makerLink(r.maker) : document.createTextNode('unknown'));
        else td.textContent = text;
        if (i >= 3) td.className = 'sg-num';
        tr.appendChild(td);
      });
      body.appendChild(tr);
    }
    $('sg-card-summary').textContent = summaryLine(card);
    $('sg-card-share').hidden = true;
    $('sg-card-share-status').textContent = '';
    if (!dialog.open) dialog.showModal();
  }

  function leaveSharedCard() {
    if (sharedScores === null) return;
    sharedScores = null;
    window.history.replaceState(null, '', `${window.location.pathname}${window.location.hash}`);
  }

  function prepareShare() {
    // The picture is drawn on its own 2D canvas; the course's WebGL canvas is never read back.
    const scoreCanvas = document.createElement('canvas');
    const card = scorecardRows(play, cardScores);
    drawScorecard(scoreCanvas.getContext('2d'), card, { scale: 2 });
    const dataUrl = scoreCanvas.toDataURL('image/png');
    const link = cardLink(window.location.href, cardScores, order);
    const file = new File([blobFromDataUrl(dataUrl)], 'skyline-golf-scorecard.png', { type: 'image/png' });
    $('sg-card-picture').src = dataUrl;
    $('sg-card-picture').alt = `Scorecard picture: ${summaryLine(card)}`;
    $('sg-card-save').href = dataUrl;
    $('sg-card-link').value = link;
    $('sg-card-share').hidden = false;
    return { link, file, text: `Skyline Rooftop Mini-Golf scorecard. ${summaryLine(card)}.` };
  }

  let shareData = null;
  async function openShareSheet() {
    if (!shareData || typeof navigator.share !== 'function') return;
    const data = { title: 'Skyline Rooftop Mini-Golf scorecard', text: shareData.text, url: shareData.link };
    if (typeof navigator.canShare === 'function' && navigator.canShare({ files: [shareData.file] })) {
      data.files = [shareData.file];
    }
    try {
      await navigator.share(data);
    } catch (err) {
      if (err?.name !== 'AbortError') $('sg-card-share-status').textContent = 'The share sheet did not open. Save the picture or copy the link instead.';
    }
  }

  $('sg-btn-scorecard').addEventListener('click', () => openScorecard(
    sharedScores ? { scores: sharedScores, kicker: 'Shared scorecard', shared: true } : {},
  ));
  function closeScorecard() {
    leaveSharedCard();
    if (dialog.open) dialog.close();
  }
  $('sg-btn-card-close').addEventListener('click', closeScorecard);
  // Escape closes the dialog itself; leaving the shared card is safe to run twice.
  dialog.addEventListener('cancel', leaveSharedCard);
  dialog.addEventListener('close', leaveSharedCard);
  $('sg-btn-card-again').addEventListener('click', () => {
    round.reset();
    closeScorecard();
    renderStrip();
    selectHole(0);
  });
  $('sg-btn-card-share').addEventListener('click', () => {
    shareData = prepareShare();
    const hasSheet = typeof navigator.share === 'function';
    $('sg-btn-card-sheet').hidden = !hasSheet;
    if (hasSheet) openShareSheet();
  });
  $('sg-btn-card-sheet').addEventListener('click', openShareSheet);
  $('sg-btn-card-copy').addEventListener('click', async () => {
    const input = $('sg-card-link');
    try {
      await navigator.clipboard.writeText(input.value);
      $('sg-card-share-status').textContent = 'Link copied.';
    } catch {
      input.select();
      $('sg-card-share-status').textContent = 'Select the link above and copy it.';
    }
  });

  // Controls --------------------------------------------------------------------------------
  $('sg-btn-reset').addEventListener('click', () => {
    if (activeIndex >= 0) round.start(play[activeIndex].id);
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
    if (activeIndex < 0) return;
    round.start(play[activeIndex].id);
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
  $('sg-btn-play-built')?.addEventListener('click', () => {
    $('sg-unbuilt').hidden = true;
    selectHole(0);
  });
  $('sg-btn-next').addEventListener('click', () => {
    if (activeIndex === play.length - 1) {
      $('sg-banner').hidden = true;
      openScorecard();
    } else {
      selectHole(activeIndex + 1);
    }
  });

  window.addEventListener('hashchange', () => {
    const target = resolveHashTarget(window.location.hash, course, index);
    if (target.kind === 'playable') {
      void selectHole(target.playIndex);
    } else if (target.kind === 'unbuilt' || target.kind === 'pending') {
      showUnbuiltNotice(target);
    }
  });

  // Small hook for headless checks.
  window.__skylineGolf = {
    game, course, round,
    selectHoleById: (id) => {
      const idx = play.findIndex((h) => h.id === id);
      if (idx >= 0) selectHole(idx);
    },
  };

  renderStrip();
  if (course.source === 'site') {
    $('sg-drawer-meta').textContent = 'The Loopfunder desk could not be reached, so only the holes published on this page are listed.';
  }
  if (play.length === 0) {
    $('sg-hole-eyebrow').textContent = 'No holes yet';
    $('sg-status').textContent = 'No holes are published yet. Build the first one on Loopfunder.';
    return;
  }

  const fromLink = cardFromSearch(window.location.search);
  const hashTarget = resolveHashTarget(window.location.hash, course, index);
  const isUnbuiltTarget = hashTarget.kind === 'unbuilt' || hashTarget.kind === 'pending';
  const initial = hashTarget.kind === 'playable' ? hashTarget.playIndex : 0;
  const loading = selectHole(initial, { updateHash: !isUnbuiltTarget });
  if (isUnbuiltTarget) {
    showUnbuiltNotice(hashTarget);
  }
  if (fromLink.status === 'ok') {
    sharedScores = fromLink.scores;
    openScorecard({ scores: sharedScores, kicker: 'Shared scorecard', shared: true });
  } else if (fromLink.status === 'invalid') {
    window.history.replaceState(null, '', `${window.location.pathname}${window.location.hash}`);
  }
  await loading;
  if (isUnbuiltTarget) {
    showUnbuiltNotice(hashTarget);
  } else if (fromLink.status === 'invalid') {
    $('sg-status').textContent = 'That scorecard link could not be read, so the course opened as normal.';
  }
}

init().catch((err) => {
  const status = $('sg-status');
  if (status) status.textContent = `Could not load course: ${err.message}`;
});
