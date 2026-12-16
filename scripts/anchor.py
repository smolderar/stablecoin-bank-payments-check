"""Writes the SHA-256 of PLAN.md to the Rayls testnet (a 0-value transaction from the test wallet to itself, the hash in the data field)."""
import hashlib
import os
import sys

from common import RPC, iso, load_config, write_json
from send import account, build_and_send, wait_receipt_and_final

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def main():
    with open(os.path.join(ROOT, "PLAN.md"), "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    note = f"PLAN.md sha256 {digest}"
    cfg = load_config()["testnet"]
    c = cfg["chains"]["rayls_testnet"]
    acct, key = account()
    if acct is None or acct.address.lower() != cfg["sender"].lower():
        print("no usable key; nothing sent")
        sys.exit(1)
    rpc = RPC(c["rpc"], "rayls_testnet")
    rec, h, t_submit = build_and_send(rpc, c["chain_id"], acct, key, acct.address, 0, "0x" + note.encode().hex())
    rec2, _ = wait_receipt_and_final(rpc, h, t_submit, 120)
    out = {"file": "PLAN.md", "sha256": digest, "data_text": note, "chain": "Rayls testnet", "chain_id": c["chain_id"],
           "from": acct.address, "to": acct.address, "tx": h, "explorer": f"https://testnet-explorer.rayls.com/tx/{h}",
           "submitted_utc": iso(t_submit), **{k: rec2.get(k) for k in ("block", "block_timestamp", "status", "receipt_ms", "finalized_ms")}}
    write_json(os.path.join(ROOT, "anchor", f"PLAN-{digest[:12]}.json"), out)
    print(out)


if __name__ == "__main__":
    main()
