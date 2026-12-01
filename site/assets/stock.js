import { combine, normalizeWeights, fmtPct, fmtNum, loadWeights, dataBase } from './score.js';

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const base = dataBase();
const ticker = (new URLSearchParams(location.search).get('t') || '').toUpperCase();
const signed = (x) => (x === null || x === undefined ? '—' : `<span class="${x < 0 ? 'neg' : 'pos'}">${fmtPct(x)}</span>`);
const kpi = (label, value, note = '') => `<div class="kpi"><div class="l">${label}</div><div class="v">${value}</div>${note ? `<div class="l">${note}</div>` : ''}</div>`;

function notFound() {
  document.title = 'ไม่พบหุ้น';
  $('content').innerHTML = `<p>ไม่พบหุ้น <b>${esc(ticker || '(ไม่ได้ระบุ)')}</b> ในรายชื่อ S&amp;P 500 หรือยังไม่มีข้อมูล</p>
    <p><a href="${$('back').getAttribute('href')}">กลับไปตารางอันดับ</a></p>`;
}

function rankOf(rows, w) {
  const scored = rows.filter((r) => r.status !== 'pending').map((r) => ({ t: r.t, s: combine(r, w) }))
    .filter((r) => r.s !== null).sort((a, b) => b.s - a.s || a.t.localeCompare(b.t));
  const i = scored.findIndex((r) => r.t === ticker);
  return { rank: i < 0 ? null : i + 1, of: rows.length };
}

function targetsCard(m) {
  const t = m.targets || {};
  if (!t.low || !t.high || !t.mean || !m.price) {
    return `<section class="card"><h2>ราคาเป้าหมายนักวิเคราะห์</h2><p class="muted">ไม่มีข้อมูลราคาเป้าหมาย</p></section>`;
  }
  const lo = Math.min(t.low, m.price), hi = Math.max(t.high, m.price);
  const pos = (v) => ((v - lo) / (hi - lo || 1)) * 100;
  const few = m.n_analysts !== null && m.n_analysts < 5;
  return `<section class="card"><h2>ราคาเป้าหมายนักวิเคราะห์</h2>
    <div class="stats">${kpi('เป้าเฉลี่ย', fmtNum(t.mean, 2, '$'))}${kpi('ห่างจากราคาตอนนี้', signed(m.upside ?? (t.mean / m.price - 1)))}${kpi('จำนวนนักวิเคราะห์', m.n_analysts ?? '—')}</div>
    <div class="range" role="img" aria-label="เป้าต่ำสุด ${t.low} ราคาปัจจุบัน ${m.price} เป้าเฉลี่ย ${t.mean} เป้าสูงสุด ${t.high}">
      <div class="track"></div><div class="mean" style="left:${pos(t.mean)}%"></div><div class="now" style="left:${pos(m.price)}%"></div>
    </div>
    <div class="range-labels"><span>ต่ำสุด ${fmtNum(t.low, 0, '$')}</span><span>ตอนนี้ ${fmtNum(m.price, 2, '$')} · เฉลี่ย ${fmtNum(t.mean, 0, '$')}</span><span>สูงสุด ${fmtNum(t.high, 0, '$')}</span></div>
    ${few ? '<p class="hint">นักวิเคราะห์น้อยกว่า 5 คน ระบบจึงไม่นำ upside ไปคิดคะแนน</p>' : ''}
  </section>`;
}

function scoreCard(m, w) {
  const sum = w.v + w.q + w.d;
  const line = (label, k, color) => {
    const v = m[k];
    const pct = Math.round((w[k] / sum) * 100);
    return `<span>${label} (${pct}%)</span><div style="height:8px;background:var(--track);border-radius:4px"><div class="fill" style="width:${v ?? 0}%;background:${color}"></div></div><span style="text-align:right;font-weight:600">${v === null ? '—' : Math.round(v)}</span>`;
  };
  return `<section class="card"><h2>ที่มาของคะแนน</h2>
    <div class="breakdown">${line('ถูก', 'v', 'var(--v)')}${line('คุณภาพ', 'q', 'var(--q)')}${line('ปันผล', 'd', '#7FA6BB')}</div>
    <ul class="reasons">${(m.reasons || []).map((r) => `<li>${esc(r)}</li>`).join('')}</ul>
  </section>`;
}

function epsCard(m) {
  const rows = (m.eps_quarters || []).map((q) => {
    const win = q.act > q.est;
    return `<tr><td>${esc(q.date)}</td><td class="num muted">${fmtNum(q.est, 2, '$')}</td><td class="num">${fmtNum(q.act, 2, '$')}</td>
      <td class="num ${win ? 'pos' : 'neg'}">${q.surprise_pct === null ? '—' : `${win ? 'ชนะ' : 'พลาด'} ${q.surprise_pct > 0 ? '+' : ''}${q.surprise_pct.toFixed(1)}%`}</td></tr>`;
  }).join('');
  return `<section class="card"><h2>EPS รายไตรมาส: จริงเทียบคาดการณ์</h2>
    ${rows ? `<div style="overflow-x:auto"><table class="tbl" style="min-width:0"><thead><tr><th style="padding:8px 0">วันประกาศงบ</th><th class="num" style="padding:8px">คาดการณ์</th><th class="num" style="padding:8px">จริง</th><th class="num" style="padding:8px">ผล</th></tr></thead><tbody>${rows}</tbody></table></div>` : '<p class="muted">ไม่มีข้อมูล EPS รายไตรมาส</p>'}
  </section>`;
}

function valueCard(m) {
  return `<section class="card"><h2>มูลค่าและกำไร</h2><div class="stats">
    ${kpi('P/E ปัจจุบัน', fmtNum(m.pe, 1), m.pe === null ? 'กำไรติดลบหรือไม่มีข้อมูล' : '')}
    ${kpi(`P/E เฉลี่ย ${m.pe_hist_years || ''} ปี`, fmtNum(m.pe_hist, 1), 'จาก EPS รายปีและราคาสิ้นปี')}
    ${kpi('Forward P/E', fmtNum(m.fpe, 1), 'จาก EPS คาดการณ์')}
    ${kpi('EPS 12 เดือนล่าสุด', fmtNum(m.eps_ttm, 2, '$'))}
    ${kpi('EPS โตเฉลี่ย/ปี', signed(m.eps_cagr))}
    ${kpi('ROE', m.roe === null ? '—' : fmtNum(m.roe * 100, 1) + '%')}
  </div></section>`;
}

function dividendCard(m) {
  const annual = (m.dividends_annual || []).slice(-10);
  const max = Math.max(...annual.map((a) => a.amount), 0) || 1;
  const bars = annual.map((a) => `<div><span>${fmtNum(a.amount, 2, '$')}</span><i style="height:${Math.max(4, (a.amount / max) * 110)}px"></i><span class="muted">${a.year}</span></div>`).join('');
  return `<section class="card wide"><h2>ปันผลย้อนหลัง (ต่อหุ้น ต่อปี)</h2>
    ${m.div_payer || annual.length ? `<div class="divbars" role="img" aria-label="${annual.map((a) => `${a.year} ${a.amount} ดอลลาร์`).join(', ')}">${bars || '<span class="muted">ไม่มีข้อมูลรายปี</span>'}</div>` : '<p class="muted">หุ้นนี้ไม่ได้จ่ายปันผล</p>'}
    <div class="stats">
      ${kpi('Dividend yield', m.div_yield === null ? '—' : fmtNum(m.div_yield * 100, 2) + '%')}
      ${kpi('จ่ายต่อเนื่องโดยไม่ลดลง', m.div_payer ? `${m.div_years} ปี` : '—')}
      ${kpi('ปันผลโตเฉลี่ย 5 ปี', signed(m.div_cagr5))}
      ${kpi('สัดส่วนจ่ายจากกำไร', m.payout === null || !m.div_payer ? '—' : fmtNum(m.payout * 100, 1) + '%')}
    </div>
  </section>`;
}

async function livePrice(m) {
  if (base === 'dev-sample') return;
  try {
    const res = await fetch(`/api/quote?t=${encodeURIComponent(ticker)}`);
    if (!res.ok) return;
    const q = await res.json();
    const el = $('price');
    el.querySelector('.v').textContent = fmtNum(q.price, 2, '$');
    el.querySelector('.l').textContent = 'ราคาล่าสุด (ดีเลย์)';
  } catch { /* keep the closing price */ }
}

async function main() {
  if (base === 'dev-sample') {
    $('back').href = 'index.html?data=dev-sample';
    $('banner').textContent = 'ข้อมูลตัวอย่าง ตัวเลขทั้งหมดไม่ใช่ข้อมูลจริง';
    $('banner').hidden = false;
  }
  if (!/^[A-Z.\-]{1,10}$/.test(ticker)) return notFound();
  let m, all;
  try {
    const [r1, r2] = await Promise.all([fetch(`${base}/stocks/${ticker}.json`), fetch(`${base}/scores.json`)]);
    if (!r1.ok) return notFound();
    m = await r1.json();
    all = r2.ok ? await r2.json() : { rows: [] };
  } catch {
    $('content').innerHTML = '<p>โหลดข้อมูลไม่สำเร็จ ลองรีเฟรชหน้านี้อีกครั้ง</p>';
    return;
  }
  const w = normalizeWeights(loadWeights());
  const total = combine(m, w);
  const { rank, of } = rankOf(all.rows, w);
  document.title = `${m.t} · ${m.n ?? ''}`;
  $('content').innerHTML = `
    <div class="head">
      <div>
        <h1>${esc(m.t)} <span>${esc(m.n)}</span></h1>
        <p class="muted" style="margin:4px 0 0;font-size:14px">${esc(m.sec)} · ${m.dr?.length ? `DR ไทย: ${esc(m.dr.join(', '))}` : 'ไม่มี DR ในไทย'} · ประกาศงบครั้งถัดไป ${esc(m.next_earnings ?? '—')}</p>
      </div>
      <div class="kpis">
        <div class="kpi" id="price"><div class="l">ราคาปิด ${esc(m.price_date ?? '')}</div><div class="v">${fmtNum(m.price, 2, '$')}</div></div>
        <div class="kpi"><div class="l">คะแนนรวม</div><div class="v">${total === null ? '—' : Math.round(total)}<span class="muted" style="font-size:16px;font-weight:400"> / 100</span></div>
          <div class="l">${rank ? `อันดับ ${rank} จาก ${of}` : m.status === 'incomplete' ? 'ข้อมูลไม่ครบ' : ''}</div></div>
      </div>
    </div>
    <div class="grid" style="margin-top:20px">${targetsCard(m)}${scoreCard(m, w)}${epsCard(m)}${valueCard(m)}${dividendCard(m)}</div>`;
  livePrice(m);
}

main();
