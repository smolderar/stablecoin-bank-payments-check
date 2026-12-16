"""Layer 1 finality watch (read-only). Records raw polls; summaries are computed later by check.py."""
import calendar
import time

from common import RPC, http_json, hexint, now


def block_time(b):
    """Block time in seconds; milliseconds where the chain gives them (Tempo timestampMillis, Base timestampMs)."""
    for k in ("timestampMillis", "timestampMs"):
        if b.get(k):
            return hexint(b[k]) / 1000
    return hexint(b["timestamp"])


def evm_watch(name, cfg, window):
    rpc = RPC(cfg["rpc"], name)
    tags, poll = cfg["tags"], cfg["poll"]
    polls, errors, step_oldest = [], [], {}
    header_keys, use_batch, last_fin = None, True, None
    fi = tags.index("finalized") if "finalized" in tags else None
    end = time.time() + window
    while time.time() < end:
        t0 = now()
        calls = [("eth_getBlockByNumber", [t, False]) for t in tags]
        res = None
        if use_batch:
            try:
                res = rpc.batch(calls)
            except Exception as e:
                use_batch = False
                errors.append([t0, "batch off: " + str(e)[:160]])
        if res is None:
            res = []
            for m, p in calls:
                try:
                    res.append(rpc.call(m, p, tries=1))
                except Exception as e:
                    res.append(None)
                    errors.append([t0, p[0] + ": " + str(e)[:160]])
        t1 = now()
        row = [t0, t1]
        for b in res:
            row += [hexint(b["number"]), block_time(b)] if b else [None, None]
        polls.append(row)
        if header_keys is None and res and res[0]:
            header_keys = {k: res[0][k] for k in res[0] if k not in ("logsBloom", "transactions", "uncles", "withdrawals", "extraData")}
        if fi is not None and res[fi]:
            fnum = hexint(res[fi]["number"])
            if last_fin is not None and fnum > last_fin + 1 and str(last_fin + 1) not in step_oldest:
                try:
                    b = rpc.call("eth_getBlockByNumber", [hex(last_fin + 1), False], tries=2)
                    step_oldest[str(last_fin + 1)] = block_time(b)
                except Exception as e:
                    errors.append([t0, "oldest: " + str(e)[:160]])
            last_fin = fnum if last_fin is None else max(last_fin, fnum)
        left = poll - (time.time() - t0)
        if left > 0:
            time.sleep(left)
    cols = ["t_request", "t_response"] + [x for t in tags for x in (t + "_number", t + "_timestamp")]
    return {"chain": name, "method": "evm", "poll_seconds": poll, "columns": cols, "polls": polls,
            "step_oldest_block_timestamp": step_oldest, "sample_header": header_keys,
            "errors": errors, "rpc_calls": rpc.calls, "rpc_failures": rpc.failures}


def solana_watch(name, cfg, window):
    rpc = RPC(cfg["rpc"], name)
    polls, blocktimes, errors = [], [], []
    end, last_bt = time.time() + window, 0
    while time.time() < end:
        t0 = now()
        try:
            res = rpc.batch([("getSlot", [{"commitment": c}]) for c in ("processed", "confirmed", "finalized")])
            polls.append([t0, now()] + res)
            if time.time() - last_bt > 15 and res[2] is not None:
                last_bt = time.time()
                for c, slot in (("confirmed", res[1]), ("finalized", res[2])):
                    try:
                        bt = rpc.call("getBlockTime", [slot], tries=1)
                        blocktimes.append([now(), c, slot, bt])
                    except Exception as e:
                        errors.append([t0, "blocktime: " + str(e)[:160]])
        except Exception as e:
            errors.append([t0, str(e)[:200]])
        left = cfg["poll"] - (time.time() - t0)
        if left > 0:
            time.sleep(left)
    return {"chain": name, "method": "solana", "poll_seconds": cfg["poll"],
            "columns": ["t_request", "t_response", "processed_slot", "confirmed_slot", "finalized_slot"],
            "polls": polls, "blocktimes": blocktimes, "blocktime_columns": ["t_observed", "commitment", "slot", "block_time"],
            "errors": errors, "rpc_calls": rpc.calls, "rpc_failures": rpc.failures}


def _iso_to_ts(s):
    return calendar.timegm(time.strptime(s.replace("Z", "")[:19], "%Y-%m-%dT%H:%M:%S"))


def stellar_watch(name, cfg, window):
    polls, errors, calls = [], [], 0
    end = time.time() + window
    while time.time() < end:
        t0 = now()
        try:
            calls += 1
            r = http_json(cfg["horizon"] + "/ledgers?order=desc&limit=1")
            rec = r["_embedded"]["records"][0]
            polls.append([t0, now(), int(rec["sequence"]), _iso_to_ts(rec["closed_at"]), rec["closed_at"]])
        except Exception as e:
            errors.append([t0, str(e)[:200]])
        left = cfg["poll"] - (time.time() - t0)
        if left > 0:
            time.sleep(left)
    return {"chain": name, "method": "stellar", "poll_seconds": cfg["poll"],
            "columns": ["t_request", "t_response", "ledger", "closed_at_ts", "closed_at"],
            "polls": polls, "errors": errors, "http_calls": calls}


def watch(name, cfg, window):
    fn = {"evm": evm_watch, "solana": solana_watch, "stellar": stellar_watch}[cfg["type"]]
    try:
        return fn(name, cfg, window)
    except Exception as e:
        return {"chain": name, "fatal": str(e)[:300]}
