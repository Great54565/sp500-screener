// Pure helpers shared by the ranking and detail pages (tested with node --test).

export const DEFAULT_WEIGHTS = Object.freeze({ v: 40, q: 40, d: 20 });
const KEYS = ['v', 'q', 'd'];

export function normalizeWeights(w) {
  if (!w || KEYS.every((k) => !(Number(w[k]) > 0))) return { ...DEFAULT_WEIGHTS };
  return Object.fromEntries(KEYS.map((k) => [k, Math.max(0, Number(w[k]) || 0)]));
}

// Weighted mean of the factors that exist; null when none do.
export function combine(row, weights) {
  const w = normalizeWeights(weights);
  let sum = 0;
  let total = 0;
  for (const k of KEYS) {
    if (row[k] === null || row[k] === undefined) continue;
    sum += row[k] * w[k];
    total += w[k];
  }
  if (total === 0) {
    const have = KEYS.filter((k) => row[k] !== null && row[k] !== undefined);
    if (!have.length) return null;
    return Math.round((have.reduce((s, k) => s + row[k], 0) / have.length) * 10) / 10;
  }
  return Math.round((sum / total) * 10) / 10;
}

function nyDate(now) {
  // en-CA formats as YYYY-MM-DD
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York' }).format(now);
}

// True when more than 3 weekdays have passed since dataAsOf (US market calendar date).
export function isStale(dataAsOf, now = new Date()) {
  if (!dataAsOf) return true;
  const end = new Date(nyDate(now) + 'T00:00:00Z');
  const d = new Date(dataAsOf + 'T00:00:00Z');
  let weekdays = 0;
  while (d < end) {
    d.setUTCDate(d.getUTCDate() + 1);
    const day = d.getUTCDay();
    if (day !== 0 && day !== 6) weekdays += 1;
  }
  return weekdays > 3;
}

export function fmtPct(x, digits = 1) {
  if (x === null || x === undefined) return '—';
  const v = x * 100;
  return (v > 0 ? '+' : '') + v.toFixed(digits) + '%';
}

export function fmtNum(x, digits = 2, prefix = '') {
  if (x === null || x === undefined) return '—';
  return prefix + Number(x).toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function loadWeights() {
  try {
    return normalizeWeights(JSON.parse(localStorage.getItem('screener.weights')));
  } catch {
    return { ...DEFAULT_WEIGHTS };
  }
}

export function saveWeights(w) {
  try {
    localStorage.setItem('screener.weights', JSON.stringify(w));
  } catch {
    /* private mode: weights just won't persist */
  }
}

export function dataBase() {
  const p = new URLSearchParams(location.search).get('data');
  return p === 'dev-sample' ? 'dev-sample' : 'data';
}
