import { combine, normalizeWeights, isStale, fmtPct, fmtNum, loadWeights, saveWeights, dataBase, DEFAULT_WEIGHTS } from './score.js';

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const PAGE = 100;

const COLUMNS = [
  { key: 'rank', label: 'อันดับ', sort: (r) => r.rank },
  { key: 't', label: 'หุ้น', sort: (r) => r.t },
  { key: 'score', label: 'คะแนนรวม', sort: (r) => r.score },
  { key: 'price', label: 'ราคา', num: true, hide: true, sort: (r) => r.price },
  { key: 'upside', label: 'ห่างราคาเป้า', num: true, hide: true, sort: (r) => r.upside },
  { key: 'pe', label: 'P/E (เฉลี่ยในอดีต)', num: true, hide: true, sort: (r) => r.pe },
  { key: 'beats', label: 'EPS ชนะคาด', num: true, hide: true, sort: (r) => (r.beats_n ? r.beats / r.beats_n : null) },
  { key: 'div_years', label: 'จ่ายปันผลต่อเนื่อง', num: true, hide: true, sort: (r) => r.div_years },
  { key: 'div_cagr5', label: 'ปันผลโต/ปี', num: true, hide: true, sort: (r) => r.div_cagr5 },
  { key: 'dr', label: 'DR ไทย', hide: true, sort: (r) => (r.dr.length ? 1 : 0) },
];

const state = { rows: [], weights: loadWeights(), sort: { key: 'score', dir: -1 }, shown: PAGE, base: dataBase() };

function scored() {
  const w = normalizeWeights(state.weights);
  const sum = w.v + w.q + w.d;
  return state.rows.map((r) => {
    const score = r.status === 'pending' ? null : combine(r, w);
    const seg = (k) => (r[k] === null ? 0 : (r[k] * w[k]) / sum);
    return { ...r, score, segV: seg('v'), segQ: seg('q'), segD: seg('d') };
  }).sort((a, b) => (b.score ?? -1) - (a.score ?? -1) || a.t.localeCompare(b.t))
    .map((r, i) => ({ ...r, rank: r.score === null ? null : i + 1 }));
}

function filtered(rows) {
  const q = $('q').value.trim().toLowerCase();
  const sec = $('sec').value;
  return rows.filter((r) =>
    (!q || r.t.toLowerCase().includes(q) || (r.n || '').toLowerCase().includes(q)) &&
    (!sec || r.sec === sec) &&
    (!$('dr').checked || r.dr.length) &&
    (!$("nodiv").checked || r.div_payer));
}

function sorted(rows) {
  const col = COLUMNS.find((c) => c.key === state.sort.key);
  const dir = state.sort.dir;
  return [...rows].sort((a, b) => {
    const pa = a.status === 'pending', pb = b.status === 'pending';
    if (pa !== pb) return pa ? 1 : -1; // pending always last
    const va = col.sort(a), vb = col.sort(b);
    if (va === null || va === undefined) return vb === null || vb === undefined ? 0 : 1;
    if (vb === null || vb === undefined) return -1;
    return (va < vb ? -1 : va > vb ? 1 : 0) * dir;
  });
}

function rowHtml(r) {
  const tag = r.status === 'pending' ? '<span class="tag wait">รอข้อมูล</span>'
    : r.status === 'incomplete' ? '<span class="tag">ข้อมูลไม่ครบ</span>' : '';
  const up = r.upside === null ? '—' : `<span class="${r.upside < 0 ? 'neg' : 'pos'}">${fmtPct(r.upside)}</span>`;
  const pe = r.pe === null ? '—' : `${fmtNum(r.pe, 1)} <span class="muted">(${r.pe_hist === null ? '—' : fmtNum(r.pe_hist, 1)})</span>`;
  const score = r.score === null ? '<span class="muted">—</span>'
    : `<div class="score"><b>${Math.round(r.score)}</b><span class="bar" role="img" aria-label="ถูก ${r.v ?? '—'} คุณภาพ ${r.q ?? '—'} ปันผล ${r.d ?? '—'}"><i style="width:${r.segV}%;background:var(--v)"></i><i style="width:${r.segQ}%;background:var(--q)"></i><i style="width:${r.segD}%;background:var(--d)"></i></span></div>`;
  return `<tr>
    <td class="muted">${r.rank ?? '—'}</td>
    <td><a class="tk" href="stock.html?t=${encodeURIComponent(r.t)}${state.base === 'dev-sample' ? '&data=dev-sample' : ''}">${esc(r.t)}</a>${tag}<div class="sub">${esc(r.n)}<span class="sec"> · ${esc(r.sec)}</span></div><div class="sub show-sm">เป้า ${up} · P/E ${r.pe === null ? '—' : fmtNum(r.pe, 1)} · ปันผล ${r.status === 'pending' ? '—' : r.div_payer ? r.div_years + ' ปี' : 'ไม่จ่าย'}</div></td>
    <td>${score}</td>
    <td class="num hide-sm">${fmtNum(r.price, 2, '$')}</td>
    <td class="num hide-sm">${up}</td>
    <td class="num hide-sm">${pe}</td>
    <td class="num hide-sm">${r.beats_n ? `${r.beats}/${r.beats_n}` : '—'}</td>
    <td class="num hide-sm">${r.status === 'pending' ? '—' : !r.div_payer ? 'ไม่จ่าย' : `${r.div_years} ปี`}</td>
    <td class="num hide-sm">${r.div_cagr5 === null ? '—' : `<span class="${r.div_cagr5 < 0 ? 'neg' : 'pos'}">${fmtPct(r.div_cagr5)}</span>`}</td>
    <td class="hide-sm">${r.dr.length ? esc(r.dr.join(', ')) : '<span class="muted">ไม่มี</span>'}</td>
  </tr>`;
}

function renderHead() {
  $('head').innerHTML = COLUMNS.map((c) => {
    const active = state.sort.key === c.key;
    const aria = active ? ` aria-sort="${state.sort.dir === 1 ? 'ascending' : 'descending'}"` : '';
    const cls = [c.num ? 'num' : '', c.hide ? 'hide-sm' : ''].join(' ').trim();
    return `<th class="${cls}"${aria}><button type="button" data-key="${c.key}">${c.label}</button></th>`;
  }).join('');
}

function render() {
  const w = normalizeWeights(state.weights);
  const sum = w.v + w.q + w.d;
  for (const k of ['v', 'q', 'd']) {
    $('w' + k).value = state.weights[k] ?? DEFAULT_WEIGHTS[k];
    $(`w${k}-o`).textContent = Math.round((w[k] / sum) * 100) + '%';
  }
  const rows = sorted(filtered(scored()));
  $('count').textContent = `แสดง ${Math.min(rows.length, state.shown)} จาก ${rows.length} ตัว`;
  $('body').innerHTML = rows.length
    ? rows.slice(0, state.shown).map(rowHtml).join('')
    : '<tr><td class="empty" colspan="10">ไม่พบหุ้นที่ตรงกับเงื่อนไข ลองล้างช่องค้นหาหรือตัวกรอง</td></tr>';
  $('more').hidden = rows.length <= state.shown;
  renderHead();
}

function wire() {
  for (const k of ['v', 'q', 'd']) {
    $('w' + k).addEventListener('input', (e) => {
      state.weights = { ...state.weights, [k]: Number(e.target.value) };
      saveWeights(state.weights);
      render();
    });
  }
  $('reset').addEventListener('click', () => { state.weights = { ...DEFAULT_WEIGHTS }; saveWeights(state.weights); render(); });
  for (const id of ['q', 'sec', 'dr', 'nodiv']) $(id).addEventListener('input', () => { state.shown = PAGE; render(); });
  $('more').addEventListener('click', () => { state.shown += PAGE; render(); });
  $('head').addEventListener('click', (e) => {
    const key = e.target.closest('button')?.dataset.key;
    if (!key) return;
    state.sort = state.sort.key === key ? { key, dir: -state.sort.dir } : { key, dir: key === 't' || key === 'rank' || key === 'pe' ? 1 : -1 };
    render();
  });
  if (matchMedia('(max-width: 720px)').matches) $('panel').open = false;
}

async function main() {
  wire();
  try {
    const res = await fetch(`${state.base}/scores.json`, { cache: 'no-cache' });
    if (!res.ok) throw new Error(res.status);
    const data = await res.json();
    state.rows = data.rows;
    const secs = [...new Set(data.rows.map((r) => r.sec).filter(Boolean))].sort();
    $('sec').insertAdjacentHTML('beforeend', secs.map((s) => `<option>${esc(s)}</option>`).join(''));
    $('asof').textContent = `ราคาปิด ${data.data_as_of ?? '—'} · ทั้งหมด ${data.count} ตัว`;
    const banner = $('banner');
    if (data.sample) {
      banner.textContent = 'ข้อมูลตัวอย่าง ตัวเลขทั้งหมดไม่ใช่ข้อมูลจริง';
      banner.hidden = false;
    } else if (isStale(data.data_as_of)) {
      banner.textContent = `ข้อมูลเก่ากว่า 3 วันทำการ (ล่าสุด ${data.data_as_of ?? 'ไม่ทราบ'}) ระบบดึงข้อมูลรายวันอาจล้มเหลว ให้เช็กหน้า Actions ใน GitHub`;
      banner.className = 'banner warn';
      banner.hidden = false;
    }
    render();
  } catch (e) {
    $('body').innerHTML = '<tr><td class="empty" colspan="10">โหลดข้อมูลไม่สำเร็จ ลองรีเฟรชหน้านี้อีกครั้ง</td></tr>';
  }
}

main();
