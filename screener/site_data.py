"""Write the JSON files the web page reads (spec §7, plan Task 5)."""
from __future__ import annotations

import json
import math
from pathlib import Path

ROW_KEYS = ["div_payer", "upside", "pe", "pe_hist", "pe_hist_years", "beats", "beats_n", "div_years", "div_cagr5"]


def _clean(obj):
    if isinstance(obj, float):
        return None if math.isnan(obj) or math.isinf(obj) else obj
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    return obj


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_clean(obj), ensure_ascii=False, allow_nan=False, separators=(",", ":")),
                    encoding="utf-8")


def _pct(x: float) -> str:
    return f"{x * 100:+.1f}%"


def reasons(m: dict) -> list[str]:
    out = []
    if m.get("pe") and m.get("pe_hist"):
        side = "ต่ำกว่า" if m["pe"] < m["pe_hist"] else "สูงกว่า"
        out.append(f"P/E {m['pe']:.1f} {side}ค่าเฉลี่ย {m['pe_hist_years']} ปีของตัวเอง ({m['pe_hist']:.1f})")
    if m.get("upside") is not None:
        out.append(f"ราคาเป้าเฉลี่ยของนักวิเคราะห์ห่างจากราคาตอนนี้ {_pct(m['upside'])}")
    if m.get("beats_n"):
        out.append(f"EPS ชนะคาดการณ์ {m['beats']} จาก {m['beats_n']} ไตรมาสล่าสุด")
    if m.get("eps_cagr") is not None:
        out.append(f"EPS รายปีโตเฉลี่ย {_pct(m['eps_cagr'])} ต่อปี")
    if m.get("div_payer"):
        out.append(f"จ่ายปันผลต่อเนื่องโดยไม่ลดลง {m['div_years']} ปี")
    else:
        out.append("ไม่ได้จ่ายปันผล คะแนนด้านปันผลจึงเป็น 0")
    return out


def status_of(score: dict | None) -> str:
    if score is None:
        return "pending"
    return "incomplete" if any(score[k] is None for k in ("v", "q", "d")) else "ok"


def build_site_data(universe: list[dict], prices: dict[str, dict], metrics: dict[str, dict],
                    scores: dict[str, dict], dr: dict[str, list[str]], out_dir: Path,
                    generated_at: str) -> None:
    rows = []
    for u in universe:
        t = u["t"]
        m = metrics.get(t, {})
        s = scores.get(t)
        p = prices.get(t) or {}
        row = {"t": t, "n": u.get("name") or m.get("name"), "sec": u.get("sector") or m.get("sector"),
               "price": p.get("price"), **{k: m.get(k) for k in ROW_KEYS},
               "dr": dr.get(t, []),
               "v": s["v"] if s else None, "q": s["q"] if s else None, "d": s["d"] if s else None,
               "status": status_of(s)}
        rows.append(row)
        if s is not None:
            _dump(out_dir / "stocks" / f"{t}.json",
                  {**m, "t": t, "n": row["n"], "sec": row["sec"], "price": p.get("price"),
                   "price_date": p.get("date"), "dr": row["dr"], "v": row["v"], "q": row["q"],
                   "d": row["d"], "status": row["status"], "reasons": reasons(m)})
    dates = [p["date"] for p in prices.values() if p.get("date")]
    _dump(out_dir / "scores.json", {"generated_at": generated_at, "data_as_of": max(dates) if dates else None,
                                    "count": len(rows), "rows": rows})
