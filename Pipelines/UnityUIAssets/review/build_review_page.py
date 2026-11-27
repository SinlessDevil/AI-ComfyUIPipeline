"""Build the sprite review page: one self-contained HTML file where a person compares every sprite with its reference,
sees the agent's recommendation and marks what to do with it. See review/README.md for the whole procedure.

Input: a spec JSON (format in README.md). Output: one HTML file with every image embedded (JPEG data URIs), so it
opens from disk, and can be published unchanged as a claude.ai Artifact with the `db` + `user` capabilities: there
the marks are shared and the agent reads them back; elsewhere they stay in the browser and "Copy summary" exports them.

Usage: python build_review_page.py spec.json out.html [--max-mb 15]
"""
import base64
import io
import json
import os
import sys

from PIL import Image

DARK, LIGHT = (32, 33, 36), (236, 232, 222)
REF_BOX = (360, 260)      # reference crop thumbnail
PANEL = 220               # each matte panel of a sprite thumbnail
QUALITY = 84


def jpeg(im):
    buf = io.BytesIO()
    im.convert('RGB').save(buf, 'JPEG', quality=QUALITY, optimize=True, progressive=True)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()


def fit(im, w, h):
    """Scale into w x h. Small sprites grow with nearest-neighbour (integer factor) so pixels stay honest."""
    s = min(w / im.width, h / im.height)
    if s >= 2:
        s = int(s)
        return im.resize((im.width * s, im.height * s), Image.NEAREST)
    if s >= 1:
        return im
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)


def ref_thumb(ref):
    """ref = {"image": path, "box": [left, top, right, bottom], "pad": px} -> crop with margin, fitted."""
    im = Image.open(ref['image']).convert('RGB')
    l, t, r, b = ref['box']
    p = ref.get('pad', 14)
    crop = im.crop((max(0, l - p), max(0, t - p), min(im.width, r + p), min(im.height, b + p)))
    return jpeg(fit(crop, *REF_BOX))


def sprite_thumb(path):
    """Sprite on a dark and a light matte side by side: halos show on dark, dark fringes on light."""
    im = fit(Image.open(path).convert('RGBA'), PANEL, PANEL)
    out = Image.new('RGB', (2 * PANEL + 6, PANEL), (128, 128, 128))
    for i, bg in enumerate((DARK, LIGHT)):
        panel = Image.new('RGBA', (PANEL, PANEL), bg + (255,))
        panel.alpha_composite(im, ((PANEL - im.width) // 2, (PANEL - im.height) // 2))
        out.paste(panel.convert('RGB'), (i * (PANEL + 6), 0))
    return jpeg(out)


def build(spec):
    img, recs = {}, []
    for r in spec['records']:
        k = r['key']
        if r.get('ref'):
            img[k + '_r'] = ref_thumb(r['ref'])
        img[k + '_s'] = sprite_thumb(r['current'])
        cands = []
        for i, c in enumerate(r.get('candidates', [])):
            img[f'{k}_c{i}'] = sprite_thumb(c['path'])
            cands.append({'label': c['label'], 'note': c.get('note', '')})
        recs.append({key: r.get(key) for key in ('key', 'id', 'sec', 'ver', 'path', 'meta', 'advice', 'recommend', 'badges')}
                    | {'hasRef': bool(r.get('ref')), 'cands': cands})
    cfg = {key: spec[key] for key in ('collection', 'storage_key', 'sections', 'choices')}
    data_js = ('const CFG = ' + json.dumps(cfg, ensure_ascii=False) + ';\nconst RECORDS = ' + json.dumps(recs, ensure_ascii=False)
               + ';\nconst IMG = ' + json.dumps(img) + ';').replace('<', '\\u003c')
    legend = ''.join(f'<li class="{c["tone"]}"><b>{esc(c["label"])}</b>: {esc(c["help"])}</li>' for c in spec['choices'])
    return (TEMPLATE.replace('%TITLE%', esc(spec['title'])).replace('%HEADING%', esc(spec.get('heading', spec['title'])))
            .replace('%LEAD%', esc(spec.get('lead', ''))).replace('%LEGEND%', legend).replace('%DATA%', data_js))


def esc(s):
    return (str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;'))


TEMPLATE = r'''<title>%TITLE%</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;700&display=swap">
<style>
/* Layout: sticky filter bar; sections of cards; each card = reference | current sprite (dark/light) | candidates, then advice and the choice. */
:root {
  --bg: #f0efe9; --surface: #fffefa; --ink: #22231f; --muted: #66685e; --line: #dad9ce;
  --accent: #2f5f73; --accent-ink: #ffffff;
  --ok: #2f7a45; --ok-soft: #dcebdc; --tweak: #a87412; --tweak-soft: #f6ead0; --regen: #b4472a; --regen-soft: #f7ddd3;
  --neutral: #55606a; --neutral-soft: #e3e6e8;
  --font-ui: "Inter", system-ui, "Segoe UI", sans-serif;
  --font-head: "Space Grotesk", "Inter", system-ui, sans-serif;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg: #15171a; --surface: #1d2024; --ink: #e9e7df; --muted: #a09e93; --line: #33363c;
  --accent: #79b6cf; --accent-ink: #0e1518;
  --ok: #72c486; --ok-soft: #1c3223; --tweak: #e2b456; --tweak-soft: #3a2f17; --regen: #ee8b6b; --regen-soft: #3d241b;
  --neutral: #aab4bd; --neutral-soft: #2a2f35; color-scheme: dark; } }
:root[data-theme="dark"] {
  --bg: #15171a; --surface: #1d2024; --ink: #e9e7df; --muted: #a09e93; --line: #33363c;
  --accent: #79b6cf; --accent-ink: #0e1518;
  --ok: #72c486; --ok-soft: #1c3223; --tweak: #e2b456; --tweak-soft: #3a2f17; --regen: #ee8b6b; --regen-soft: #3d241b;
  --neutral: #aab4bd; --neutral-soft: #2a2f35; color-scheme: dark; }
* { box-sizing: border-box; }
body { background: var(--bg); color: var(--ink); font: 15px/1.45 var(--font-ui); }
body::before { content: ""; position: fixed; inset: 0 0 auto; height: env(safe-area-inset-top, 0px); z-index: 10; background: var(--bg); }
.wrap { max-width: 1440px; margin: 0 auto; padding-block: 20px 80px; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }
h1 { font: 700 26px/1.2 var(--font-head); margin: 0 0 6px; text-wrap: balance; }
.lead { color: var(--muted); margin: 0 0 10px; max-width: 78ch; }
.legend { display: flex; flex-wrap: wrap; gap: 6px 18px; margin: 0 0 14px; padding: 0; list-style: none; font-size: 14px; max-width: 120ch; }
.legend b { font-weight: 600; }
.legend .ok b, .stat.ok b { color: var(--ok); } .legend .tweak b, .stat.tweak b { color: var(--tweak); }
.legend .regen b, .stat.regen b { color: var(--regen); } .legend .neutral b, .stat.neutral b { color: var(--neutral); }
.bar { position: sticky; top: env(safe-area-inset-top, 0px); z-index: 5; background: var(--bg); border-bottom: 1px solid var(--line); padding-block: 10px; display: flex; flex-direction: column; gap: 8px; }
.row { display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: center; }
.stats { display: flex; gap: 14px; flex-wrap: wrap; font-variant-numeric: tabular-nums; font-size: 14px; }
.stat b { font: 700 18px var(--font-head); }
.chips { display: flex; gap: 6px; flex-wrap: wrap; }
.chip { font: 500 13px var(--font-ui); padding: 5px 11px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); cursor: pointer; }
.chip[aria-pressed="true"] { background: var(--ink); color: var(--bg); border-color: var(--ink); }
.sep { width: 1px; align-self: stretch; background: var(--line); }
input[type="search"] { font: inherit; padding: 6px 10px; border-radius: 8px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); width: 200px; max-width: 100%; }
.btn { font: 600 13px var(--font-ui); padding: 7px 14px; border-radius: 8px; border: 1px solid var(--accent); background: var(--accent); color: var(--accent-ink); cursor: pointer; }
.btn.ghost { background: transparent; color: var(--accent); }
.btn.warn { border-color: var(--ok); background: var(--ok); color: var(--accent-ink); }
.save { font-size: 12px; color: var(--muted); }
button:focus-visible, textarea:focus-visible, input:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.section-title { font: 700 18px var(--font-head); margin: 26px 0 10px; display: flex; gap: 10px; align-items: baseline; flex-wrap: wrap; }
.section-title span { font: 500 13px var(--font-ui); color: var(--muted); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 560px), 1fr)); gap: 12px; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 12px; display: flex; flex-direction: column; gap: 8px; min-width: 0; }
.card.ok { border-color: var(--ok); } .card.tweak { border-color: var(--tweak); } .card.regen { border-color: var(--regen); } .card.neutral { border-color: var(--neutral); }
.head { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
.key { font: 700 15px var(--font-head); color: var(--muted); font-variant-numeric: tabular-nums; }
.name { font-weight: 600; word-break: break-word; }
.pill { font: 600 11px var(--font-ui); letter-spacing: .04em; padding: 2px 7px; border-radius: 999px; border: 1px solid var(--line); color: var(--muted); }
.pill.hot { color: var(--accent); border-color: var(--accent); }
.verdict { margin-left: auto; font: 600 12px var(--font-ui); }
.verdict.ok { color: var(--ok); } .verdict.tweak { color: var(--tweak); } .verdict.regen { color: var(--regen); } .verdict.neutral { color: var(--neutral); }
.meta { font-size: 12px; color: var(--muted); display: flex; flex-wrap: wrap; gap: 4px 10px; }
.meta code { font: 12px ui-monospace, Consolas, monospace; word-break: break-all; }
.imgs { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.6fr); gap: 6px; }
.imgs.c1 { grid-template-columns: minmax(0, .8fr) minmax(0, 1.3fr) minmax(0, 1.3fr); }
@media (max-width: 640px) { .imgs, .imgs.c1 { grid-template-columns: 1fr; } }
.imgs figure { margin: 0; min-width: 0; }
.imgs img { display: block; width: 100%; height: auto; border-radius: 6px; border: 1px solid var(--line); cursor: zoom-in; background: var(--bg); }
.imgs figcaption { font-size: 11px; color: var(--muted); margin-top: 2px; }
.advice { margin: 0; font-size: 14px; padding: 8px 10px; border-radius: 8px; background: var(--bg); border: 1px solid var(--line); }
.advice b { font-weight: 600; }
.toggle { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 6px; }
.toggle button { font: 600 13px var(--font-ui); padding: 7px 4px; border-radius: 8px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); cursor: pointer; position: relative; }
.toggle button.rec::after { content: "★"; position: absolute; top: 1px; right: 5px; font-size: 10px; color: var(--accent); }
.toggle button.on.ok { background: var(--ok-soft); border-color: var(--ok); }
.toggle button.on.tweak { background: var(--tweak-soft); border-color: var(--tweak); }
.toggle button.on.regen { background: var(--regen-soft); border-color: var(--regen); }
.toggle button.on.neutral { background: var(--neutral-soft); border-color: var(--neutral); }
textarea { width: 100%; font: 14px/1.4 var(--font-ui); color: var(--ink); background: var(--bg); border: 1px solid var(--line); border-radius: 8px; padding: 8px; resize: vertical; min-height: 40px; }
.empty { color: var(--muted); padding: 20px 0; }
dialog { border: none; padding: 0; background: transparent; max-width: 96vw; max-height: 92vh; }
dialog::backdrop { background: rgba(0,0,0,.8); }
dialog .pair { display: flex; gap: 10px; flex-wrap: wrap; justify-content: center; align-items: center; }
dialog img { display: block; max-width: min(94vw, 720px); max-height: 40vh; width: auto; height: auto; border-radius: 8px; }
dialog p { color: #fff; margin: 6px 0 0; text-align: center; font-size: 13px; }
.out { margin-top: 10px; }
.out textarea { min-height: 140px; font: 12px ui-monospace, Consolas, monospace; }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>

<div class="wrap">
  <h1>%HEADING%</h1>
  <p class="lead">%LEAD%</p>
  <ul class="legend">%LEGEND%</ul>
  <div class="bar">
    <div class="row">
      <div class="stats" id="stats"></div>
      <button class="btn" id="copy" type="button">Скопировать итог</button>
      <button class="btn ghost" id="bulk" type="button">Видимые без отметки → как советует Claude</button>
      <span class="save" id="save"></span>
    </div>
    <div class="row">
      <div class="chips" role="group" aria-label="Отметка" id="fState"></div>
      <span class="sep" aria-hidden="true"></span>
      <div class="chips" role="group" aria-label="Версия" id="fVer"></div>
      <input type="search" id="q" placeholder="Поиск: 12, coin, Map…" aria-label="Поиск">
    </div>
    <div class="row"><div class="chips" role="group" aria-label="Раздел" id="fSec"></div></div>
  </div>
  <div class="out" id="out" hidden><textarea id="outText" readonly aria-label="Итог"></textarea></div>
  <div id="list"></div>
</div>
<dialog id="zoom"><div class="pair" id="zoomPair"></div><p id="zoomCap"></p></dialog>

<script>
%DATA%
const CH = Object.fromEntries(CFG.choices.map(c => [c.id, c]));
const state = {};   // id -> {v, note}
let db = null;
const F = { state: 'all', ver: 'all', sec: 'all' };
const byId = Object.fromEntries(RECORDS.map(r => [r.id, r]));

function cur(r) { const s = state[r.id] || {}; return { v: s.v || '', note: s.note || '' }; }
function loadLocal() { try { Object.assign(state, JSON.parse(localStorage.getItem(CFG.storage_key) || '{}')); } catch (e) {} }
function saveLocal() { try { localStorage.setItem(CFG.storage_key, JSON.stringify(state)); } catch (e) {} }
function allowed(r, c) { return !c.needs_candidate || r.cands.length >= +c.needs_candidate; }  // true = 1, a number = that many candidates

const saveEl = document.getElementById('save');
const timers = {};
function persist(id) {
  saveLocal();
  if (!db) { saveEl.textContent = 'Сохранено в этом браузере'; return; }
  clearTimeout(timers[id]);
  saveEl.textContent = 'Сохраняю…';
  timers[id] = setTimeout(async () => {
    const s = state[id] || {};
    try { await db.doc(CFG.collection + '/' + id).set({ v: s.v || '', note: s.note || '', key: byId[id].key }); saveEl.textContent = 'Сохранено'; }
    catch (e) { saveEl.textContent = 'Не сохранилось на сервере, копия есть в браузере'; }
    delete timers[id];
  }, 700);
}

function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === 'class') e.className = v; else if (k === 'text') e.textContent = v; else e.setAttribute(k, v);
  }
  for (const k of kids) if (k) e.append(k);
  return e;
}
function fig(r, k, cap) {
  const i = el('img', { src: IMG[r.key + k], alt: cap, loading: 'lazy' });
  i.addEventListener('click', () => openZoom(r));
  return el('figure', {}, i, el('figcaption', { text: cap }));
}

function card(r) {
  const c = cur(r);
  const root = el('article', { class: 'card', id: 'c-' + r.id });
  const vEl = el('span', { class: 'verdict' });
  const head = el('div', { class: 'head' }, el('span', { class: 'key', text: '#' + r.key }), el('span', { class: 'name', text: r.id }),
    el('span', { class: 'pill', text: r.ver }));
  for (const b of r.badges || []) head.append(el('span', { class: 'pill hot', text: b }));
  head.append(vEl);
  const imgs = el('div', { class: 'imgs' + (r.cands.length ? ' c1' : '') });
  if (r.hasRef) imgs.append(fig(r, '_r', 'референс'));
  imgs.append(fig(r, '_s', 'сейчас · тёмный / светлый'));
  r.cands.forEach((cd, i) => imgs.append(fig(r, '_c' + i, cd.label + ' · тёмный / светлый')));
  const meta = el('div', { class: 'meta' });
  for (const m of r.meta || []) meta.append(el('span', { text: m }));
  meta.append(el('code', { text: r.path }));
  root.append(head, imgs, meta);
  if (r.advice) {
    const rc = CH[r.recommend];
    root.append(el('p', { class: 'advice' }, el('b', { text: 'Claude советует: ' + (rc ? rc.label : '—') + '. ' }), document.createTextNode(r.advice)));
  }
  const btns = {};
  const row = el('div', { class: 'toggle' });
  for (const ch of CFG.choices) {
    if (!allowed(r, ch)) continue;
    const b = el('button', { type: 'button', id: ch.id + '-' + r.id, text: ch.label, title: ch.id === r.recommend ? 'Рекомендация Claude' : '' });
    b.addEventListener('click', () => {
      const now = cur(r).v === ch.id ? '' : ch.id;
      state[r.id] = { ...(state[r.id] || {}), v: now }; paint(); persist(r.id); stats();
    });
    btns[ch.id] = b; row.append(b);
  }
  function paint() {
    const v = cur(r).v, ch = CH[v];
    for (const [k, b] of Object.entries(btns)) {
      b.className = CH[k].tone + (v === k ? ' on' : '') + (k === r.recommend ? ' rec' : '');
      b.setAttribute('aria-pressed', String(v === k));
    }
    root.className = 'card ' + (ch ? ch.tone : '');
    vEl.className = 'verdict ' + (ch ? ch.tone : ''); vEl.textContent = ch ? ch.label : '';
  }
  paint();
  const ta = el('textarea', { id: 'n-' + r.id, rows: '2', placeholder: 'Что не так, что должно стать ближе к референсу…', 'aria-label': '#' + r.key + ' заметка' });
  ta.value = c.note;
  ta.addEventListener('input', () => { state[r.id] = { ...(state[r.id] || {}), note: ta.value }; persist(r.id); stats(); });
  root.append(row, ta);
  return root;
}

function visible(r) {
  const c = cur(r);
  if (F.state === 'open' && c.v) return false;
  if (CH[F.state] && c.v !== F.state) return false;
  if (F.state === 'cand' && !r.cands.length) return false;
  if (F.state === 'notes' && !c.note.trim()) return false;
  if (F.state.startsWith('rec:') && r.recommend !== F.state.slice(4)) return false;
  if (F.ver !== 'all' && r.ver !== F.ver) return false;
  if (F.sec !== 'all' && r.sec !== F.sec) return false;
  const q = document.getElementById('q').value.trim().toLowerCase().replace(/^#/, '');
  if (q && !(r.key === q || r.id.toLowerCase().includes(q) || r.path.toLowerCase().includes(q))) return false;
  return true;
}

function render() {
  const list = document.getElementById('list');
  list.replaceChildren();
  let shown = 0;
  for (const [sec, title] of Object.entries(CFG.sections)) {
    const all = RECORDS.filter(r => r.sec === sec);
    const rs = all.filter(visible);
    if (!rs.length) continue;
    shown += rs.length;
    const grid = el('div', { class: 'grid' });
    rs.forEach(r => grid.append(card(r)));
    list.append(el('h2', { class: 'section-title' }, document.createTextNode(title + ' · ' + rs.length),
      el('span', { text: 'отмечено ' + all.filter(r => cur(r).v).length + ' из ' + all.length })), grid);
  }
  if (!shown) list.append(el('p', { class: 'empty', text: 'Ничего не найдено. Сбрось фильтр или поиск.' }));
  stats();
}

function stats() {
  const box = document.getElementById('stats');
  box.replaceChildren();
  let open = RECORDS.length;
  for (const ch of CFG.choices) {
    const n = RECORDS.filter(r => cur(r).v === ch.id).length; open -= n;
    box.append(el('span', { class: 'stat ' + ch.tone }, el('b', { text: String(n) }), document.createTextNode(' ' + ch.label.toLowerCase())));
  }
  box.append(el('span', { class: 'stat' }, el('b', { text: String(open) }), document.createTextNode(' без отметки')));
}

function summary() {
  const lines = [];
  for (const ch of CFG.choices) {
    const rs = RECORDS.filter(r => cur(r).v === ch.id);
    if (!rs.length) continue;
    lines.push(ch.label + ' (' + rs.length + '):');
    rs.forEach(r => lines.push('  #' + r.key + ' ' + r.id + (cur(r).note.trim() ? ': ' + cur(r).note.trim() : '')));
    lines.push('');
  }
  lines.push('Без отметки: ' + RECORDS.filter(r => !cur(r).v).length);
  const other = RECORDS.filter(r => !cur(r).v && cur(r).note.trim());
  if (other.length) { lines.push('', 'Заметки без отметки:'); other.forEach(r => lines.push('  #' + r.key + ' ' + r.id + ': ' + cur(r).note.trim())); }
  return lines.join('\n');
}
document.getElementById('copy').addEventListener('click', async () => {
  const text = summary(), out = document.getElementById('out'), ta = document.getElementById('outText');
  ta.value = text; out.hidden = false;
  try { await navigator.clipboard.writeText(text); saveEl.textContent = 'Итог скопирован'; }
  catch (e) { ta.focus(); ta.select(); saveEl.textContent = 'Выдели текст в поле и скопируй вручную'; }
});

// Two-step bulk action: first click arms, second confirms.
const bulk = document.getElementById('bulk');
let armed = null;
bulk.addEventListener('click', () => {
  const rs = RECORDS.filter(r => visible(r) && !cur(r).v && r.recommend);
  if (!armed) {
    if (!rs.length) { saveEl.textContent = 'Среди видимых нет спрайтов без отметки'; return; }
    bulk.textContent = 'Отметить ' + rs.length + ' как советует Claude? Нажми ещё раз';
    bulk.className = 'btn warn';
    armed = setTimeout(disarm, 4000);
    return;
  }
  disarm();
  rs.forEach(r => { state[r.id] = { ...(state[r.id] || {}), v: r.recommend }; persist(r.id); });
  render();
});
function disarm() { clearTimeout(armed); armed = null; bulk.textContent = 'Видимые без отметки → как советует Claude'; bulk.className = 'btn ghost'; }

function chips(host, key, opts) {
  const box = document.getElementById(host);
  for (const [v, t] of opts) {
    const b = el('button', { class: 'chip', type: 'button', 'aria-pressed': String(F[key] === v), text: t });
    b.addEventListener('click', () => { F[key] = v; box.querySelectorAll('.chip').forEach(x => x.setAttribute('aria-pressed', String(x === b))); render(); });
    box.append(b);
  }
}
const recIds = [...new Set(RECORDS.map(r => r.recommend).filter(Boolean))];
chips('fState', 'state', [['all', 'Все'], ['open', 'Без отметки'], ['cand', 'Есть новая версия'],
  ...recIds.map(id => ['rec:' + id, 'Совет: ' + CH[id].label.toLowerCase()]),
  ...CFG.choices.map(c => [c.id, 'Отмечено: ' + c.label.toLowerCase()]), ['notes', 'С заметкой']]);
const vers = [...new Set(RECORDS.map(r => r.ver))].sort().reverse();
chips('fVer', 'ver', [['all', 'Все версии'], ...vers.map(v => [v, v])]);
chips('fSec', 'sec', [['all', 'Все разделы'], ...Object.entries(CFG.sections).map(([k, t]) => [k, t + ' ' + RECORDS.filter(r => r.sec === k).length])]);
let qt;
document.getElementById('q').addEventListener('input', () => { clearTimeout(qt); qt = setTimeout(render, 150); });

const dlg = document.getElementById('zoom');
function openZoom(r) {
  const pair = document.getElementById('zoomPair');
  pair.replaceChildren();
  const keys = (r.hasRef ? ['_r'] : []).concat(['_s'], r.cands.map((_, i) => '_c' + i));
  keys.forEach(k => pair.append(el('img', { src: IMG[r.key + k], alt: '' })));
  document.getElementById('zoomCap').textContent = '#' + r.key + ' ' + r.id + ' · ' + (r.hasRef ? 'референс, ' : '') + 'сейчас' + r.cands.map(c => ', ' + c.label).join('');
  dlg.showModal();
}
dlg.addEventListener('click', () => dlg.close());

loadLocal();
render();

(async () => {
  try { db = await window.claude?.use?.('db') ?? null; } catch (e) { db = null; }
  if (!db) { saveEl.textContent = 'Отметки хранятся в этом браузере, в конце нажми «Скопировать итог»'; return; }
  saveEl.textContent = 'Подключаюсь…';
  const t = setTimeout(() => { saveEl.textContent = 'Сервер пока не отвечает, отметки сохраняются в браузере'; }, 10000);
  let first = true;
  db.collection(CFG.collection).onSnapshot(snap => {
    if (!snap.metadata.fromCache) clearTimeout(t);
    let dirty = false;
    const seen = new Set();
    for (const d of snap.docs) {
      const v = d.data();
      if (!v || !byId[d.id]) continue;
      seen.add(d.id);
      if (timers[d.id]) continue;
      const mine = state[d.id] || {};
      if ((mine.v || '') !== (v.v || '') || (mine.note || '') !== (v.note || '')) { state[d.id] = { v: v.v || '', note: v.note || '' }; dirty = true; }
    }
    // First sync: push marks made before the server answered.
    if (first && !snap.metadata.fromCache) {
      first = false;
      for (const id of Object.keys(state)) if (!seen.has(id) && byId[id] && (state[id].v || state[id].note)) persist(id);
    }
    if (!snap.metadata.fromCache && !Object.keys(timers).length) saveEl.textContent = 'Синхронизировано';
    if (dirty) { saveLocal(); render(); }
  }, e => { clearTimeout(t); saveEl.textContent = 'Сервер недоступен, отметки сохраняются в браузере'; db = null; });
})();
</script>
'''


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        raise SystemExit(__doc__)
    max_mb = float(args[args.index('--max-mb') + 1]) if '--max-mb' in args else 15.0
    spec = json.load(open(args[0], encoding='utf-8'))
    page = build(spec)
    os.makedirs(os.path.dirname(os.path.abspath(args[1])), exist_ok=True)
    open(args[1], 'w', encoding='utf-8').write(page)
    mb = os.path.getsize(args[1]) / 1024 / 1024
    print(f'{args[1]}  {len(spec["records"])} records  {mb:.2f} MB')
    if mb > max_mb:
        raise SystemExit(f'page is {mb:.1f} MB, over {max_mb} MB: lower QUALITY/PANEL or split the records')


if __name__ == '__main__':
    main()
