"""Writes a short digest.txt next to each run's raw files (for a quick look; check.py does the real numbers)."""
import json
import os
import statistics as st
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(st.median(xs), 6) if xs else None


def short(v, n=90):
    s = json.dumps(v) if not isinstance(v, str) else v
    return s if len(s) <= n else s[:n] + "..."


def digest(d):
    L = []
    j = lambda f: json.load(open(os.path.join(d, f))) if os.path.exists(os.path.join(d, f)) else {}
    fees, watch, sends, ctl, prices = j("fees.json"), j("watch.json"), j("sends.json"), j("controls.json"), j("prices.json")
    L.append(f"prices {prices.get('usd')} errors={prices.get('errors')}")
    L.append("== FEES")
    for n, f in fees.items():
        ss = f.get("samples", [])
        L.append(f"{n}: n={len(ss)} cand={f.get('candidates')} logwin={f.get('log_window')} scanwin={f.get('scan_window')} "
                 f"bs={f.get('blockscout_used')} types={f.get('tx_types')} skip_ns={f.get('skipped_not_simple')} fatal={f.get('fatal')}")
        if ss:
            L.append(f"   fee_usd med={med([s.get('fee_usd') for s in ss])} min={min((s.get('fee_usd') or 0) for s in ss)} "
                     f"max={max((s.get('fee_usd') or 0) for s in ss)} gas_med={med([s.get('gas_used') for s in ss])} "
                     f"price_med={med([s.get('effective_gas_price') for s in ss])} kinds={sorted({s.get('kind') for s in ss})} "
                     f"vis={all(s.get('sender_visible') and s.get('receiver_visible') and s.get('amount_visible') for s in ss)}")
        errs = []
        for e in f.get("errors", []):
            k = e[:110]
            if k not in errs:
                errs.append(k)
        for e in errs[:3]:
            L.append(f"   err: {e}")
        if n in ("tempo", "arc", "rayls") and f.get("raw_examples"):
            ex = f["raw_examples"][0]
            tx, rc = ex.get("tx", {}), ex.get("receipt", {})
            L.append(f"   tx keys: {sorted(tx.keys())}")
            L.append(f"   rc: { {k: rc[k] for k in rc if k not in ('logs', 'logsBloom')} }")
            for lg in rc.get("logs", [])[:4]:
                L.append(f"   log {lg['address']} t0={lg['topics'][0][:10] if lg.get('topics') else None} topics={len(lg.get('topics', []))} data={lg.get('data', '')[:66]}")
    L.append("== WATCH")
    for n, w in watch.items():
        p = w.get("polls", [])
        if not p:
            L.append(f"{n}: no polls fatal={w.get('fatal')} errors={w.get('errors', [])[:2]}")
            continue
        rtt = med([r[1] - r[0] for r in p])
        cols = w.get("columns", [])
        L.append(f"{n}: polls={len(p)} errors={len(w.get('errors', []))} rtt_med={rtt} cols={cols}")
        L.append(f"   first={p[0][:12]}")
        L.append(f"   last={p[-1][:12]}")
        if w.get("method") == "evm" and "finalized_number" in cols:
            li, fi = cols.index("latest_number"), cols.index("finalized_number")
            ft = cols.index("finalized_timestamp")
            eq = sum(1 for r in p if r[li] is not None and r[li] == r[fi])
            lag = [r[li] - r[fi] for r in p if r[li] is not None and r[fi] is not None]
            dist = len({r[fi] for r in p})
            delays, prev = [], None
            for r in p:
                if r[fi] is not None and r[fi] != prev:
                    if prev is not None:
                        delays.append(round(r[1] - r[ft], 2))
                    prev = r[fi]
            L.append(f"   fin==latest {eq}/{len(p)} lag_blocks med={med(lag)} max={max(lag) if lag else None} distinct_fin={dist} "
                     f"newest_delay med={med(delays)} max={max(delays) if delays else None} n={len(delays)} oldest={short(w.get('step_oldest_block_timestamp'))}")
            hk = w.get("sample_header") or {}
            L.append(f"   header keys: {sorted(hk.keys())}")
            L.append(f"   header ts-like: { {k: hk[k] for k in hk if 'time' in k.lower() or 'millis' in k.lower()} }")
        if w.get("method") == "solana":
            lag = [r[2] - r[4] for r in p if r[2] and r[4]]
            lagc = [r[2] - r[3] for r in p if r[2] and r[3]]
            L.append(f"   processed-finalized slots med={med(lag)} max={max(lag) if lag else None}; processed-confirmed med={med(lagc)}")
            L.append(f"   blocktimes: {short(w.get('blocktimes', [])[:4], 300)}")
        if w.get("method") == "stellar":
            seqs = [r[2] for r in p]
            L.append(f"   ledgers {min(seqs)}..{max(seqs)} lag_first_seen med={med([r[1] - r[3] for r in p])}")
        for e in w.get("errors", [])[:2]:
            L.append(f"   err: {short(e, 140)}")
    L.append("== SENDS")
    for n, s in sends.items():
        L.append(f"{n}: " + short({k: s.get(k) for k in ("tx", "skipped", "error", "receipt_ms", "finalized_ms", "finalized_error", "gas_used",
                                                       "effective_gas_price", "l1_fee", "fee_native", "block", "base_fee", "gas_price",
                                                       "native_balance_before", "token_balance_before", "send_ack_ms")}, 600))
    L.append("== CONTROLS")
    for n, c in ctl.items():
        if c.get("fatal"):
            L.append(f"{n}: fatal {c['fatal']}")
            continue
        if "tokens" in c:
            for lab, t in c["tokens"].items():
                views = {k: (v[:20] + ".." + v[-8:] if isinstance(v, str) and len(v) > 30 else v) for k, v in t.get("views", {}).items()
                         if not str(v).startswith("error") and v not in ("0x", None)}
                errv = [k for k, v in t.get("views", {}).items() if str(v).startswith("error")]
                fic = [k for k, v in (t.get("functions_in_code") or {}).items() if v]
                imp = {a: [k for k, v in i["functions_in_code"].items() if v] for a, i in (t.get("implementation") or {}).items()}
                L.append(f"{n}/{lab} {t.get('address')} code={t.get('code_bytes')} fic={fic} impl={imp}")
                L.append(f"   views ok={short(views, 700)}")
                L.append(f"   views error={errv[:12]} first_err={short(next((v for v in t.get('views', {}).values() if str(v).startswith('error')), ''), 140)}")
        else:
            L.append(f"{n}: " + short({k: v for k, v in c.items() if k != 't'}, 500))
    return "\n".join(L) + "\n"


def main(paths):
    for d in paths:
        with open(os.path.join(d, "digest.txt"), "w") as f:
            f.write(digest(d))


if __name__ == "__main__":
    targets = sys.argv[1:]
    if not targets:
        for sub in ("dry", "runs"):
            base = os.path.join(ROOT, "data", sub)
            if os.path.isdir(base):
                targets += [os.path.join(base, x) for x in sorted(os.listdir(base)) if not os.path.exists(os.path.join(base, x, "digest.txt"))]
    main(targets)
