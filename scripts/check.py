"""Recomputes every number in the results from the raw run files (data/runs/*), writes results/summary.json,
results/TABLE.md and data/SHA256SUMS. Run: python scripts/check.py  (no network needed)."""
import glob
import hashlib
import json
import math
import os
import statistics as st

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RUNS = sorted(glob.glob(os.path.join(ROOT, "data", "runs", "*")))


def pct(xs, p):
    xs = sorted(x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x)))
    if not xs:
        return None
    k = (len(xs) - 1) * p / 100
    f, c = math.floor(k), math.ceil(k)
    return xs[f] if f == c else xs[f] + (xs[c] - xs[f]) * (k - f)


def stats(xs, nd=3):
    xs = [x for x in xs if x is not None]
    if not xs:
        return {"n": 0}
    r = lambda v: round(v, nd) if v is not None else None
    return {"n": len(xs), "p50": r(pct(xs, 50)), "p95": r(pct(xs, 95)), "max": r(max(xs)), "min": r(min(xs))}


def load(run, name):
    p = os.path.join(run, name)
    return json.load(open(p)) if os.path.exists(p) else {}


def evm_finality(w):
    """Per finalization step: delay of the newest block (seen-as-final time minus its timestamp) and of the oldest
    block of the step (when known). Also how often the finalized block was the newest block."""
    cols, polls = w["columns"], w["polls"]
    li, fi, ft = cols.index("latest_number"), cols.index("finalized_number"), cols.index("finalized_timestamp")
    oldest = {int(k): v for k, v in (w.get("step_oldest_block_timestamp") or {}).items()}
    newest, old, prev = [], [], None
    eq = sum(1 for r in polls if r[li] is not None and r[li] == r[fi])
    lag_blocks = [r[li] - r[fi] for r in polls if r[li] is not None and r[fi] is not None]
    for r in polls:
        if r[fi] is None:
            continue
        if prev is not None and r[fi] > prev:
            newest.append(r[1] - r[ft])
            if r[fi] > prev + 1 and (prev + 1) in oldest:
                old.append(r[1] - oldest[prev + 1])
            elif r[fi] == prev + 1:
                old.append(r[1] - r[ft])
        prev = r[fi] if prev is None else max(prev, r[fi])
    out = {"newest": newest, "oldest": old, "final_is_latest": (eq, len(polls)), "lag_blocks": lag_blocks}
    if "safe_number" in cols:
        si, stt = cols.index("safe_number"), cols.index("safe_timestamp")
        safe, prev = [], None
        for r in polls:
            if r[si] is None:
                continue
            if prev is not None and r[si] > prev:
                safe.append(r[1] - r[stt])
            prev = r[si] if prev is None else max(prev, r[si])
        out["safe_newest"] = safe
    lt = cols.index("latest_timestamp")
    seen, first = {}, []
    for r in polls:
        if r[li] is not None and r[li] not in seen:
            seen[r[li]] = r[lt]
            first.append(r[1] - r[lt])
    nums = sorted(seen)
    out["block_interval"] = [(seen[b] - seen[a]) / (b - a) for a, b in zip(nums, nums[1:]) if b > a] if len(nums) > 1 else []
    out["latest_seen_lag"] = first[1:]
    return out


def solana_finality(w):
    polls = w["polls"]
    lag = [r[2] - r[4] for r in polls if r[2] and r[4]]
    slot_time = None
    if len(polls) > 2 and polls[-1][2] and polls[0][2] and polls[-1][2] > polls[0][2]:
        slot_time = (polls[-1][1] - polls[0][1]) / (polls[-1][2] - polls[0][2])
    return {"lag_slots": lag, "slot_time": slot_time, "lag_seconds": [x * slot_time for x in lag] if slot_time else []}


def stellar_finality(w):
    polls, seen = w["polls"], {}
    for r in polls:
        if r[2] not in seen:
            seen[r[2]] = (r[1], r[3])
    seqs = sorted(seen)
    first = [seen[s][0] - seen[s][1] for s in seqs[1:]]          # the first ledger was already there when we looked
    close = [(seen[b][1] - seen[a][1]) / (b - a) for a, b in zip(seqs, seqs[1:]) if b > a]
    return {"first_seen": first, "close_interval": close}


def main():
    agg = {"runs": [], "finality": {}, "fees": {}, "sends": {}, "controls": {}, "errors": {}}
    fin, fee_seen, sends = {}, {}, {}
    for run in RUNS:
        meta = load(run, "meta.json")
        agg["runs"].append({"run": os.path.basename(run), "started_utc": meta.get("started_utc"), "seconds": meta.get("seconds")})
        for n, w in load(run, "watch.json").items():
            f = fin.setdefault(n, {})
            agg["errors"].setdefault(n, {"watch_errors": 0, "fee_errors": 0, "fatal": 0})
            if w.get("fatal") or not w.get("polls"):
                agg["errors"][n]["fatal"] += 1
                continue
            agg["errors"][n]["watch_errors"] += len(w.get("errors", []))
            r = evm_finality(w) if w["method"] == "evm" else solana_finality(w) if w["method"] == "solana" else stellar_finality(w)
            for k, v in r.items():
                if isinstance(v, list):
                    f.setdefault(k, []).extend(v)
                elif isinstance(v, tuple):
                    a, b = f.get(k, (0, 0)); f[k] = (a + v[0], b + v[1])
                elif v is not None:
                    f.setdefault(k, []).append(v)
        for n, fr in load(run, "fees.json").items():
            agg["errors"].setdefault(n, {"watch_errors": 0, "fee_errors": 0, "fatal": 0})
            agg["errors"][n]["fee_errors"] += len(fr.get("errors", []))
            for s in fr.get("samples", []):
                fee_seen.setdefault(n, {})[s["tx"]] = s                 # the same transfer seen in two runs counts once
        for n, s in load(run, "sends.json").items():
            sends.setdefault(n, []).append(s)
        c = load(run, "controls.json")
        if c:
            agg["controls"] = c                                          # the newest run's reading
    for n, f in fin.items():
        out = {}
        for k, v in f.items():
            out[k] = {"final_share": round(v[0] / v[1], 4), "polls": v[1]} if isinstance(v, tuple) else stats(v)
        agg["finality"][n] = out
    for n, d in fee_seen.items():
        ss = list(d.values())
        agg["fees"][n] = {"transfers": len(ss), "fee_usd": stats([s.get("fee_usd") for s in ss], 7),
                          "all_visible": all(s.get("sender_visible") and s.get("receiver_visible") and s.get("amount_visible") for s in ss),
                          "kinds": sorted({s.get("kind") for s in ss})}
    for n, lst in sends.items():
        ok = [s for s in lst if s.get("tx") and s.get("status") == 1]
        agg["sends"][n] = {"attempts": len(lst), "confirmed": len(ok), "skipped": sum(1 for s in lst if s.get("skipped")),
                           "errors": sum(1 for s in lst if s.get("error")),
                           "receipt_s": stats([s["receipt_ms"] / 1000 for s in ok if s.get("receipt_ms") is not None]),
                           "finalized_s": stats([s["finalized_ms"] / 1000 for s in ok if s.get("finalized_ms") is not None]),
                           "not_finalized_in_time": sum(1 for s in ok if s.get("finalized_error")),
                           "fee_native": stats([s.get("fee_native") for s in ok], 9),
                           "txs": [s["tx"] for s in ok]}
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    json.dump(agg, open(os.path.join(ROOT, "results", "summary.json"), "w"), indent=1)

    # table (numbers only; the README explains them)
    L = ["| Chain | Finality (seen as final after block time, p50 / p95) | Fee per stablecoin transfer, USD (p50 / p95) | Transfers sampled | Sender, receiver, amount public |", "|---|---|---|---|---|"]
    for n in ["ethereum", "base", "solana", "stellar", "arc", "tempo", "rayls"]:
        f, fe = agg["finality"].get(n, {}), agg["fees"].get(n, {})
        if n == "solana":
            fs = f.get("lag_seconds", {})
        elif n == "stellar":
            fs = f.get("first_seen", {})
        else:
            fs = f.get("oldest", {}) if f.get("oldest", {}).get("n") else f.get("newest", {})
        fu = fe.get("fee_usd", {})
        L.append(f"| {n} | {fs.get('p50')} s / {fs.get('p95')} s | {fu.get('p50')} / {fu.get('p95')} | {fe.get('transfers', 0)} | {'yes' if fe.get('all_visible') else 'see data'} |")
    L += ["", "| Testnet payment (own) | Confirmed / attempts | Receipt s (p50 / p95) | Final s (p50 / p95) |", "|---|---|---|---|"]
    for n, s in agg["sends"].items():
        L.append(f"| {n} | {s['confirmed']} / {s['attempts']} | {s['receipt_s'].get('p50')} / {s['receipt_s'].get('p95')} | {s['finalized_s'].get('p50')} / {s['finalized_s'].get('p95')} |")
    L.append(f"\nRuns: {len(RUNS)}. Recomputed by scripts/check.py from data/runs/*.")
    open(os.path.join(ROOT, "results", "TABLE.md"), "w").write("\n".join(L) + "\n")

    # manifest of every raw file
    lines = []
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "runs", "*", "*.json")) + glob.glob(os.path.join(ROOT, "anchor", "*.json"))):
        lines.append(f"{hashlib.sha256(open(p, 'rb').read()).hexdigest()}  {os.path.relpath(p, ROOT)}")
    open(os.path.join(ROOT, "data", "SHA256SUMS"), "w").write("\n".join(lines) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
