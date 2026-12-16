"""Shared helpers: JSON-RPC and HTTP with retries, timing, output."""
import json
import os
import time
import urllib.error
import urllib.request

HEADERS = {
    "User-Agent": "Mozilla/5.0 (stablecoin-bank-payments-check)",
    "Content-Type": "application/json",
    "Accept": "application/json",
}


def http_json(url, payload=None, timeout=20):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=HEADERS, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


class RPCError(Exception):
    pass


class RPC:
    """JSON-RPC client with a list of endpoints; retries move to the next endpoint."""

    def __init__(self, urls, name=""):
        self.urls = urls if isinstance(urls, list) else [urls]
        self.name = name
        self.calls = 0
        self.failures = 0

    def call(self, method, params=None, tries=3):
        last = None
        for i in range(tries):
            url = self.urls[i % len(self.urls)]
            try:
                self.calls += 1
                r = http_json(url, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []})
                if isinstance(r, dict) and r.get("error"):
                    raise RPCError(json.dumps(r["error"])[:300])
                return r["result"]
            except Exception as e:  # network or RPC error
                self.failures += 1
                last = e
                time.sleep(0.4 * (i + 1))
        raise last

    def batch(self, calls, tries=2):
        """calls = [(method, params), ...]; returns list of results (None for an item that failed)."""
        last = None
        for i in range(tries):
            url = self.urls[i % len(self.urls)]
            try:
                self.calls += 1
                payload = [{"jsonrpc": "2.0", "id": k, "method": m, "params": p} for k, (m, p) in enumerate(calls)]
                r = http_json(url, payload)
                if not isinstance(r, list):
                    raise RPCError("batch not supported: " + json.dumps(r)[:200])
                out = [None] * len(calls)
                for item in r:
                    if "result" in item:
                        out[item["id"]] = item["result"]
                return out
            except Exception as e:
                self.failures += 1
                last = e
                time.sleep(0.4 * (i + 1))
        raise last


def hexint(h):
    return int(h, 16) if isinstance(h, str) else h


def now():
    return round(time.time(), 3)


def iso(ts=None):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts if ts is not None else time.time()))


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=False)


def load_config():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "..", "config", "chains.json")) as f:
        return json.load(f)
