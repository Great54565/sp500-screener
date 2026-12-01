// Cloudflare Pages Function: GET /api/quote?t=GOOGL -> { t, price, time }
// Delayed quote from Yahoo's chart endpoint. Sits behind Cloudflare Access with the site.

const TICKER = /^[A-Z.\-]{1,10}$/;

export async function onRequestGet({ request }) {
  const t = (new URL(request.url).searchParams.get('t') || '').toUpperCase();
  if (!TICKER.test(t)) {
    return Response.json({ error: 'bad ticker' }, { status: 400 });
  }
  const url = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(t)}?range=1d&interval=5m`;
  try {
    const res = await fetch(url, {
      headers: { 'User-Agent': 'Mozilla/5.0 (personal screener)' },
      cf: { cacheTtl: 60, cacheEverything: true },
    });
    if (!res.ok) throw new Error(`upstream ${res.status}`);
    const meta = (await res.json())?.chart?.result?.[0]?.meta;
    if (!meta || typeof meta.regularMarketPrice !== 'number') throw new Error('no price');
    return Response.json(
      { t, price: meta.regularMarketPrice, time: new Date(meta.regularMarketTime * 1000).toISOString() },
      { headers: { 'Cache-Control': 'private, max-age=60' } },
    );
  } catch (e) {
    return Response.json({ error: 'quote unavailable' }, { status: 502 });
  }
}
