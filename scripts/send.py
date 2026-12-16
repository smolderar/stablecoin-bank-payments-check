"""Layer 2: our own stablecoin payments, Bank A -> Bank B, TESTNET ONLY.
Signs only for the chain IDs in config testnet.allowed_chain_ids and checks the endpoint's chain ID first."""
import os
import time

from common import RPC, hexint, iso, load_config, now

ALLOWED = {7295799, 5042002, 11155111, 84532}  # hard-coded on purpose: testnets only


def _pad(x):
    return hex(x)[2:].rjust(64, "0") if isinstance(x, int) else x.lower().replace("0x", "").rjust(64, "0")


def account():
    from eth_account import Account
    key = os.environ.get("TESTNET_SENDER_KEY", "").strip()
    if not key:
        return None, None
    acct = Account.from_key(key)
    return acct, key


def build_and_send(rpc, chain_id, acct, key, to, value, data, min_max_fee=0):
    """Returns (record, tx_hash). Raises on refusal."""
    from eth_account import Account
    if chain_id not in ALLOWED:
        raise RuntimeError(f"refused: chain id {chain_id} is not an allowed testnet")
    cid = hexint(rpc.call("eth_chainId"))
    if cid != chain_id:
        raise RuntimeError(f"refused: endpoint chain id {cid} != expected {chain_id}")
    rec = {}
    nonce = hexint(rpc.call("eth_getTransactionCount", [acct.address, "pending"]))
    est = hexint(rpc.call("eth_estimateGas", [{"from": acct.address, "to": to, "value": hex(value), "data": data}]))
    gas = max(21000, int(est * 1.25))
    latest = rpc.call("eth_getBlockByNumber", ["latest", False])
    base = hexint(latest["baseFeePerGas"]) if latest.get("baseFeePerGas") else None
    tx = {"chainId": chain_id, "nonce": nonce, "to": to, "value": value, "data": data, "gas": gas}
    if base is not None:
        try:
            tip = hexint(rpc.call("eth_maxPriorityFeePerGas", tries=1))
        except Exception:
            tip = 10**9
        tip = max(tip, 1)
        max_fee = max(2 * base + tip, min_max_fee, base + tip)
        tx.update({"type": 2, "maxFeePerGas": max_fee, "maxPriorityFeePerGas": min(tip, max_fee)})
        rec.update({"base_fee": base, "max_fee": max_fee, "tip": tip})
        worst = gas * max_fee
    else:
        gp = hexint(rpc.call("eth_gasPrice"))
        tx["gasPrice"] = gp
        rec["gas_price"] = gp
        worst = gas * gp
    bal = hexint(rpc.call("eth_getBalance", [acct.address, "latest"]))
    rec.update({"native_balance_before": bal, "gas_limit": gas, "estimate": est, "nonce": nonce})
    if bal < worst + value:
        raise RuntimeError(f"skipped: native balance {bal} < worst-case cost {worst + value}")
    signed = Account.sign_transaction(tx, key)
    raw = getattr(signed, "raw_transaction", None) or getattr(signed, "rawTransaction")
    raw_hex = "0x" + bytes(raw).hex()
    t_submit = time.time()
    h = rpc.call("eth_sendRawTransaction", [raw_hex], tries=1)
    rec["t_submit"] = round(t_submit, 3)
    rec["t_submit_iso"] = iso(t_submit)
    rec["send_ack_ms"] = round((time.time() - t_submit) * 1000)
    return rec, h, t_submit


def wait_receipt_and_final(rpc, h, t_submit, final_timeout):
    rec = {}
    rc = None
    while time.time() - t_submit < 180:
        try:
            rc = rpc.call("eth_getTransactionReceipt", [h], tries=1)
        except Exception:
            rc = None
        if rc:
            break
        time.sleep(0.2)
    if not rc:
        rec["error"] = "no receipt within 180 s"
        return rec, None
    t_rc = time.time()
    rec["receipt_ms"] = round((t_rc - t_submit) * 1000)
    rec["status"] = hexint(rc["status"])
    rec["block"] = hexint(rc["blockNumber"])
    rec["gas_used"] = hexint(rc["gasUsed"])
    rec["effective_gas_price"] = hexint(rc.get("effectiveGasPrice") or "0x0")
    rec["l1_fee"] = hexint(rc.get("l1Fee") or "0x0")
    rec["fee_native"] = (rec["gas_used"] * rec["effective_gas_price"] + rec["l1_fee"]) / 1e18
    try:
        blk = rpc.call("eth_getBlockByNumber", [rc["blockNumber"], False])
        rec["block_timestamp"] = hexint(blk["timestamp"])
        for k in ("timestampMillis", "timestampMs"):
            if blk.get(k):
                rec["block_timestamp_ms"] = hexint(blk[k])
    except Exception as e:
        rec["block_error"] = str(e)[:120]
    # finality: first moment the finalized block number reaches the receipt's block
    fin_err = 0
    while time.time() - t_submit < final_timeout:
        try:
            f = rpc.call("eth_getBlockByNumber", ["finalized", False], tries=1)
            if f and hexint(f["number"]) >= rec["block"]:
                rec["finalized_ms"] = round((time.time() - t_submit) * 1000)
                rec["finalized_block_seen"] = hexint(f["number"])
                break
        except Exception as e:
            fin_err += 1
            if fin_err >= 5:
                rec["finalized_error"] = str(e)[:160]
                break
        elapsed = time.time() - t_submit
        time.sleep(0.25 if elapsed < 15 else (1 if elapsed < 120 else 5))
    else:
        rec["finalized_error"] = f"not finalized within {final_timeout} s"
    return rec, rc


def send_payment(name, c, cfg_t, dry):
    out = {"chain": name, "chain_id": c["chain_id"], "payment": c["label"], "t": now(), "t_iso": iso()}
    try:
        acct, key = account()
        if acct is None:
            out["skipped"] = "no key in environment"
            return out
        if acct.address.lower() != cfg_t["sender"].lower():
            out["skipped"] = "key does not belong to the sender wallet"
            return out
        rpc = RPC(c["rpc"], name)
        recv = cfg_t["receiver"]
        if c["kind"] == "native":
            to, value, data = recv, c["amount"], "0x"
        else:
            to, value, data = c["token"], 0, "0xa9059cbb" + _pad(recv) + _pad(c["amount"])
            bal = hexint(rpc.call("eth_call", [{"to": c["token"], "data": "0x70a08231" + _pad(acct.address)}, "latest"]))
            out["token_balance_before"] = bal
            if bal < c["amount"]:
                out["skipped"] = f"token balance {bal} < {c['amount']}"
                return out
        rec, h, t_submit = build_and_send(rpc, c["chain_id"], acct, key, to, value, data, c.get("min_max_fee", 0))
        out.update(rec)
        out["tx"] = h
        timeout = min(c["final_timeout"], 240) if dry else c["final_timeout"]
        rec2, _ = wait_receipt_and_final(rpc, h, t_submit, timeout)
        out.update(rec2)
        out["rpc_calls"], out["rpc_failures"] = rpc.calls, rpc.failures
    except Exception as e:
        msg = str(e)[:300]
        out["skipped" if msg.startswith(("skipped", "refused")) else "error"] = msg
    return out


if __name__ == "__main__":
    import json
    cfg = load_config()["testnet"]
    for n, c in cfg["chains"].items():
        print(json.dumps(send_payment(n, c, cfg, dry=True), indent=1))
