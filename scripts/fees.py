"""Layer 1 fees and visibility (read-only): recent successful direct stablecoin transfers per chain."""
import time

from common import RPC, http_json, hexint, now

TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
SEL_TRANSFER = "0xa9059cbb"
SEL_TRANSFER_MEMO = "0x95777d59"


def get_prices():
    out = {"t": now(), "source": {}, "usd": {}, "errors": []}
    for sym in ("ETH", "SOL", "XLM"):
        try:
            r = http_json(f"https://api.coinbase.com/v2/prices/{sym}-USD/spot")
            out["usd"][sym] = float(r["data"]["amount"])
            out["source"][sym] = f"api.coinbase.com/v2/prices/{sym}-USD/spot"
        except Exception as e:
            out["errors"].append(f"coinbase {sym}: {str(e)[:120]}")
            try:
                pair = {"ETH": "ETHUSD", "SOL": "SOLUSD", "XLM": "XLMUSD"}[sym]
                r = http_json(f"https://api.kraken.com/0/public/Ticker?pair={pair}")
                out["usd"][sym] = float(list(r["result"].values())[0]["c"][0])
                out["source"][sym] = f"api.kraken.com Ticker {pair}"
            except Exception as e2:
                out["errors"].append(f"kraken {sym}: {str(e2)[:120]}")
    return out


def _main_call(tx):
    """Return (to, input, value) of a transaction, also for Tempo transactions that carry a calls list."""
    if tx.get("calls"):
        if len(tx["calls"]) != 1:
            return None, None, None
        c = tx["calls"][0]
        return (c.get("to") or "").lower(), c.get("input") or c.get("data") or "0x", hexint(c.get("value") or "0x0")
    return (tx.get("to") or "").lower(), tx.get("input") or "0x", hexint(tx.get("value") or "0x0")


def _classify(tx, cfg, token_addrs):
    to, inp, val = _main_call(tx)
    if to is None:
        return None
    sel = inp[:10].lower()
    is_token = to in token_addrs or (cfg.get("tip20_prefix") and to.startswith(cfg["tip20_prefix"]))
    if is_token and sel in (SEL_TRANSFER, SEL_TRANSFER_MEMO) and len(inp) >= 138:
        return {"kind": "token_transfer", "token": to, "receiver": "0x" + inp[34:74], "amount_raw": int(inp[74:138], 16)}
    if cfg.get("native_transfers") and to and inp in ("0x", "") and val > 0:
        return {"kind": "native_transfer", "token": "native", "receiver": to, "amount_raw": val}
    return None


def evm_fees(name, cfg, prices, n=20, budget=150):
    rpc = RPC(cfg["rpc"], name)
    t_start = time.time()
    token_addrs = {a.lower() for a, _ in cfg["tokens"].values()}
    out = {"chain": name, "t": now(), "samples": [], "errors": [], "raw_examples": [], "tx_types": {}}
    head = hexint(rpc.call("eth_blockNumber"))
    out["head_block"] = head
    cand, seen = [], set()

    # 1) token Transfer logs, newest blocks first
    rng = cfg.get("log_range", 0)
    step = 500 if cfg.get("tip20_prefix") else min(max(rng, 1), 5000)
    hi = head
    while rng and hi > head - rng and len(cand) < 3 * n and time.time() - t_start < budget / 2:
        lo = max(hi - step + 1, head - rng + 1)
        flt = {"fromBlock": hex(lo), "toBlock": hex(hi), "topics": [TRANSFER_TOPIC]}
        if not cfg.get("tip20_prefix"):
            flt["address"] = list(token_addrs)
        try:
            logs = rpc.call("eth_getLogs", [flt], tries=2)
            for lg in sorted(logs, key=lambda x: (hexint(x["blockNumber"]), hexint(x.get("logIndex", "0x0"))), reverse=True):
                addr = lg["address"].lower()
                if cfg.get("tip20_prefix") and not addr.startswith(cfg["tip20_prefix"]) and addr not in token_addrs:
                    continue
                if lg["transactionHash"] not in seen:
                    seen.add(lg["transactionHash"])
                    cand.append(lg["transactionHash"])
        except Exception as e:
            out["errors"].append(f"logs {lo}-{hi}: {str(e)[:160]}")
            if step > 50:
                step //= 4
                continue
        hi = lo - 1
    out["log_window"] = [hi + 1, head]

    # 2) native transfers (stablecoin-gas chains): scan newest blocks
    found_native = []
    if cfg.get("native_transfers") and cfg.get("scan_blocks"):
        b = head
        while b > head - cfg["scan_blocks"] and len(found_native) < n and time.time() - t_start < budget * 0.75:
            nums = list(range(b, max(b - 20, head - cfg["scan_blocks"]), -1))
            try:
                blocks = rpc.batch([("eth_getBlockByNumber", [hex(x), True]) for x in nums])
            except Exception as e:
                out["errors"].append(f"scan {b}: {str(e)[:160]}")
                blocks = []
            for blk in blocks:
                if not blk:
                    continue
                for tx in blk.get("transactions", []):
                    c = _classify(tx, cfg, token_addrs)
                    if c and c["kind"] == "native_transfer" and tx["hash"] not in seen:
                        seen.add(tx["hash"])
                        found_native.append(tx["hash"])
            b = nums[-1] - 1
        out["scan_window"] = [b + 1, head]

    # 3) Blockscout lists (coin and token transfers) as an extra source of candidates (low-traffic chains)
    if cfg.get("blockscout") and len(cand) + len(found_native) < n:
        out["blockscout_types"] = {}
        for typ in ("coin_transfer", "token_transfer"):
            params = f"filter=validated&type={typ}"
            for _page in range(4):
                try:
                    r = http_json(cfg["blockscout"] + "/transactions?" + params)
                except Exception as e:
                    out["errors"].append(f"blockscout {typ}: {str(e)[:160]}")
                    break
                for it in r.get("items", []):
                    for tt in it.get("transaction_types") or it.get("tx_types") or []:
                        out["blockscout_types"][tt] = out["blockscout_types"].get(tt, 0) + 1
                    h = it.get("hash")
                    if h and h not in seen and it.get("status") == "ok":
                        seen.add(h)
                        cand.append(h)
                nxt = r.get("next_page_params")
                if not nxt or len(cand) >= 6 * n:
                    break
                params = f"filter=validated&type={typ}&" + "&".join(f"{k}={v}" for k, v in nxt.items() if v is not None)
        out["blockscout_used"] = True

    # 4) check each candidate: direct transfer, success, fee
    for h in found_native + cand:
        if len(out["samples"]) >= n or time.time() - t_start > budget:
            break
        try:
            tx = rpc.call("eth_getTransactionByHash", [h])
            ttype = str(tx.get("type"))
            out["tx_types"][ttype] = out["tx_types"].get(ttype, 0) + 1
            c = _classify(tx, cfg, token_addrs)
            if not c:
                continue
            rc = rpc.call("eth_getTransactionReceipt", [h])
            if hexint(rc.get("status", "0x0")) != 1:
                continue
            gas_used = hexint(rc["gasUsed"])
            price = hexint(rc.get("effectiveGasPrice") or tx.get("gasPrice") or "0x0")
            l1 = hexint(rc.get("l1Fee") or "0x0")
            fee_raw = gas_used * price + l1
            unit = cfg["fee_unit"]
            if unit == "ETH":
                fee_usd = fee_raw / 1e18 * prices["usd"]["ETH"] if "ETH" in prices["usd"] else None
            else:
                fee_usd = fee_raw / 1e18
            s = {"tx": h, "block": hexint(tx["blockNumber"]), "type": ttype, "kind": c["kind"], "token": c["token"],
                 "gas_used": gas_used, "effective_gas_price": price, "l1_fee": l1, "fee_native": fee_raw / 1e18,
                 "fee_unit": "ETH" if unit == "ETH" else "USD", "fee_usd": fee_usd,
                 "sender_visible": bool(tx.get("from")), "receiver_visible": bool(c["receiver"]),
                 "amount_visible": c["amount_raw"] is not None, "amount_raw": c["amount_raw"]}
            for k in ("feeToken", "feePayer", "fee_token", "feeCurrency"):
                if k in rc or k in tx:
                    s[k] = rc.get(k, tx.get(k))
            out["samples"].append(s)
            if len(out["raw_examples"]) < 2:
                out["raw_examples"].append({"tx": tx, "receipt": rc})
        except Exception as e:
            out["errors"].append(f"{h}: {str(e)[:160]}")
    out["candidates"] = len(found_native) + len(cand)
    out["rpc_calls"], out["rpc_failures"] = rpc.calls, rpc.failures
    return out


SOL_SIMPLE = {"spl-token", "spl-token-2022", "spl-memo", "spl-associated-token-account", "system",
              "ComputeBudget111111111111111111111111111111"}


def solana_fees(name, cfg, prices, n=20, budget=150):
    rpc = RPC(cfg["rpc"], name)
    t_start = time.time()
    out = {"chain": name, "t": now(), "samples": [], "errors": [], "raw_examples": [], "skipped_not_simple": 0}
    sigs = rpc.call("getSignaturesForAddress", [cfg["usdc_mint"], {"limit": 60, "commitment": "finalized"}])
    for s in sigs:
        if len(out["samples"]) >= n or time.time() - t_start > budget:
            break
        if s.get("err") is not None:
            continue
        try:
            time.sleep(0.35)
            tx = rpc.call("getTransaction", [s["signature"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0, "commitment": "finalized"}])
            if not tx or tx["meta"].get("err") is not None:
                continue
            ixs = tx["transaction"]["message"]["instructions"]
            progs = {ix.get("program") or ix.get("programId") for ix in ixs}
            tix = [ix for ix in ixs if ix.get("program") in ("spl-token", "spl-token-2022")
                   and isinstance(ix.get("parsed"), dict) and ix["parsed"].get("type") in ("transfer", "transferChecked")]
            if not progs <= SOL_SIMPLE or len(tix) != 1:
                out["skipped_not_simple"] += 1
                continue
            info = tix[0]["parsed"]["info"]
            if info.get("mint") not in (None, cfg["usdc_mint"]):
                continue
            fee = tx["meta"]["fee"]
            amt = info.get("tokenAmount", {}).get("amount") or info.get("amount")
            out["samples"].append({
                "tx": s["signature"], "slot": tx["slot"], "kind": tix[0]["parsed"]["type"], "fee_lamports": fee,
                "fee_native": fee / 1e9, "fee_unit": "SOL",
                "fee_usd": fee / 1e9 * prices["usd"]["SOL"] if "SOL" in prices["usd"] else None,
                "sender_visible": bool(info.get("authority") or info.get("source")),
                "receiver_visible": bool(info.get("destination")), "amount_visible": amt is not None, "amount_raw": amt})
            if len(out["raw_examples"]) < 1:
                out["raw_examples"].append(tx)
        except Exception as e:
            out["errors"].append(f"{s['signature'][:20]}: {str(e)[:160]}")
    out["rpc_calls"], out["rpc_failures"] = rpc.calls, rpc.failures
    return out


def stellar_fees(name, cfg, prices, n=20, budget=150):
    t_start = time.time()
    hz = cfg["horizon"]
    out = {"chain": name, "t": now(), "samples": [], "errors": [], "raw_examples": []}
    latest = int(http_json(hz + "/ledgers?order=desc&limit=1")["_embedded"]["records"][0]["sequence"])
    out["head_ledger"] = latest
    pays = []
    seq = latest
    while seq > latest - 80 and len(pays) < 2 * n and time.time() - t_start < budget / 2:
        try:
            r = http_json(f"{hz}/ledgers/{seq}/payments?limit=200&include_failed=false")
            for p in r["_embedded"]["records"]:
                if p.get("type") == "payment" and p.get("asset_code") == "USDC" and p.get("asset_issuer") == cfg["usdc_issuer"]:
                    pays.append(p)
        except Exception as e:
            out["errors"].append(f"ledger {seq}: {str(e)[:160]}")
        seq -= 1
    out["ledger_window"] = [seq + 1, latest]
    done = set()
    for p in pays:
        if len(out["samples"]) >= n or time.time() - t_start > budget:
            break
        h = p["transaction_hash"]
        if h in done:
            continue
        done.add(h)
        try:
            tx = http_json(f"{hz}/transactions/{h}")
            fee = int(tx["fee_charged"])
            out["samples"].append({
                "tx": h, "ledger": tx["ledger"], "kind": "payment", "operation_count": tx["operation_count"],
                "fee_stroops": fee, "fee_native": fee / 1e7, "fee_unit": "XLM",
                "fee_usd": fee / 1e7 * prices["usd"]["XLM"] if "XLM" in prices["usd"] else None,
                "sender_visible": bool(p.get("from")), "receiver_visible": bool(p.get("to")),
                "amount_visible": p.get("amount") is not None, "amount": p.get("amount")})
            if not out["raw_examples"]:
                out["raw_examples"].append({"payment": p, "transaction": {k: tx[k] for k in tx if k not in ("envelope_xdr", "result_xdr", "result_meta_xdr", "fee_meta_xdr", "_links")}})
        except Exception as e:
            out["errors"].append(f"{h[:16]}: {str(e)[:160]}")
    return out


def fees(name, cfg, prices):
    fn = {"evm": evm_fees, "solana": solana_fees, "stellar": stellar_fees}[cfg["type"]]
    try:
        return fn(name, cfg, prices)
    except Exception as e:
        return {"chain": name, "fatal": str(e)[:300], "samples": []}
