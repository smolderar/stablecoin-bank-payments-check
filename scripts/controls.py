"""Issuer controls (read-only): contract view calls, function selectors in contract code, Solana mint authorities, Stellar issuer flags."""
from common import RPC, http_json, now

VIEWS = {
    "paused()": "0x5c975abb", "blacklister()": "0xbd102430", "pauser()": "0x9fd0506d",
    "masterMinter()": "0x35d99f35", "owner()": "0x8da5cb5b", "transferPolicyId()": "0x9c4bad29",
    "symbol()": "0x95d89b41", "decimals()": "0x313ce567", "totalSupply()": "0x18160ddd",
    "PAUSE_ROLE()": "0x389ed267", "ISSUER_ROLE()": "0x82aefa24", "BURN_BLOCKED_ROLE()": "0x32ad9be8",
}
WRITE_FUNCS = {
    "blacklist(address)": "f9f92be4", "pause()": "8456cb59", "unpause()": "3f4ba83a",
    "freeze(address)": "8d1fdf2f", "freezeAccount(address)": "f26c159f",
    "burnBlocked(address,uint256)": "ec0cf3dc", "changeTransferPolicyId(uint64)": "fd5e9420",
}


def _selectors_in_code(code):
    code = code.lower().replace("0x", "")
    return {f: ("63" + s) in code for f, s in WRITE_FUNCS.items()}


def evm_controls(name, cfg, extra_tokens=()):
    rpc = RPC(cfg["rpc"], name)
    out = {"chain": name, "t": now(), "tokens": {}, "errors": []}
    tokens = dict(cfg["tokens"])
    for a in extra_tokens:
        tokens.setdefault(a, [a, None])
    for label, (addr, _dec) in tokens.items():
        t = {"address": addr, "views": {}}
        try:
            code = rpc.call("eth_getCode", [addr, "latest"])
            t["code_bytes"] = (len(code) - 2) // 2
            t["functions_in_code"] = _selectors_in_code(code) if len(code) > 2 else None
            impls = {}
            for slot in cfg.get("proxy_slots", []):
                v = rpc.call("eth_getStorageAt", [addr, slot, "latest"])
                if v and int(v, 16):
                    impl = "0x" + v[-40:]
                    icode = rpc.call("eth_getCode", [impl, "latest"])
                    impls[impl] = {"slot": slot, "code_bytes": (len(icode) - 2) // 2, "functions_in_code": _selectors_in_code(icode)}
            t["implementation"] = impls
        except Exception as e:
            out["errors"].append(f"{label} code: {str(e)[:160]}")
        for fn, sel in VIEWS.items():
            try:
                t["views"][fn] = rpc.call("eth_call", [{"to": addr, "data": sel}, "latest"], tries=1)
            except Exception as e:
                t["views"][fn] = "error: " + str(e)[:120]
        out["tokens"][label] = t
    return out


def solana_controls(name, cfg):
    rpc = RPC(cfg["rpc"], name)
    r = rpc.call("getAccountInfo", [cfg["usdc_mint"], {"encoding": "jsonParsed"}])
    info = r["value"]["data"]["parsed"]["info"]
    return {"chain": name, "t": now(), "mint": cfg["usdc_mint"], "owner_program": r["value"]["owner"],
            "freezeAuthority": info.get("freezeAuthority"), "mintAuthority": info.get("mintAuthority"),
            "decimals": info.get("decimals"), "extensions": info.get("extensions")}


def stellar_controls(name, cfg):
    hz = cfg["horizon"]
    acc = http_json(f"{hz}/accounts/{cfg['usdc_issuer']}")
    asset = http_json(f"{hz}/assets?asset_code=USDC&asset_issuer={cfg['usdc_issuer']}")
    rec = asset["_embedded"]["records"][0] if asset["_embedded"]["records"] else {}
    return {"chain": name, "t": now(), "issuer": cfg["usdc_issuer"], "account_flags": acc.get("flags"),
            "home_domain": acc.get("home_domain"), "asset_flags": rec.get("flags")}


def controls(name, cfg, extra_tokens=()):
    try:
        if cfg["type"] == "evm":
            return evm_controls(name, cfg, extra_tokens)
        if cfg["type"] == "solana":
            return solana_controls(name, cfg)
        return stellar_controls(name, cfg)
    except Exception as e:
        return {"chain": name, "fatal": str(e)[:300]}
