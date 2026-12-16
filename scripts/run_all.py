"""One measurement run: prices, fees, issuer controls, finality watch (mainnet, read-only) and own testnet payments, in parallel.
MODE=full writes to data/runs/<UTC time>/ (only when config/START exists, at most 24 runs); MODE=dry writes a short run to data/dry/."""
import os
import sys
import threading
import time

from common import iso, load_config, write_json
from controls import controls
from fees import fees, get_prices
from send import send_payment
from watch import watch

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MAX_RUNS = 24


def main():
    mode = os.environ.get("MODE", "dry")
    runs_dir = os.path.join(ROOT, "data", "runs")
    if mode == "full":
        if not os.path.exists(os.path.join(ROOT, "config", "START")):
            print("config/START missing: full runs not enabled yet")
            return
        done = len([d for d in os.listdir(runs_dir)]) if os.path.isdir(runs_dir) else 0
        if done >= MAX_RUNS:
            print(f"{done} runs already recorded; the watch is complete")
            return
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out_dir = os.path.join(ROOT, "data", "runs" if mode == "full" else "dry", stamp)
    window = 900 if mode == "full" else 60
    cfg = load_config()
    mains, tnet = cfg["mainnet"], cfg["testnet"]
    t0 = time.time()
    meta = {"mode": mode, "started_utc": iso(t0), "watch_seconds": window, "runner": os.environ.get("RUNNER_NAME"),
            "github_run_id": os.environ.get("GITHUB_RUN_ID"), "commit": os.environ.get("GITHUB_SHA")}

    prices = get_prices()
    write_json(os.path.join(out_dir, "prices.json"), prices)

    results = {"fees": {}, "watch": {}, "sends": {}, "controls": {}}

    def run(kind, name, fn, *args):
        try:
            results[kind][name] = fn(*args)
        except Exception as e:
            results[kind][name] = {"chain": name, "fatal": str(e)[:300]}

    # sends and the finality watch start together; fees and controls run next to them
    threads, fee_threads = [], []
    for n, c in tnet["chains"].items():
        threads.append(threading.Thread(target=run, args=("sends", n, send_payment, n, c, tnet, mode != "full")))
    for n, c in mains.items():
        threads.append(threading.Thread(target=run, args=("watch", n, watch, n, c, window)))
        fee_threads.append(threading.Thread(target=run, args=("fees", n, fees, n, c, prices)))
    threads += fee_threads
    for t in threads:
        t.start()
    # controls after fees for Tempo (probe the TIP-20 tokens seen in transfers), others right away
    ctl = []
    for n, c in mains.items():
        if n == "tempo":
            continue
        ctl.append(threading.Thread(target=run, args=("controls", n, controls, n, c)))
    for t in ctl:
        t.start()
    for t in ctl:
        t.join()
    for t in fee_threads:
        t.join()
    tempo_tokens = sorted({s["token"] for s in results["fees"].get("tempo", {}).get("samples", []) if s.get("token", "").startswith("0x")})[:6]
    run("controls", "tempo", controls, "tempo", mains["tempo"], tempo_tokens)
    for t in threads:
        t.join()

    meta["finished_utc"] = iso()
    meta["seconds"] = round(time.time() - t0, 1)
    for k, v in results.items():
        write_json(os.path.join(out_dir, f"{k}.json"), v)
    write_json(os.path.join(out_dir, "meta.json"), meta)

    # short log for the Actions page
    lines = [f"run {stamp} mode={mode} seconds={meta['seconds']}"]
    for n, f in results["fees"].items():
        lines.append(f"fees {n}: samples={len(f.get('samples', []))} errors={len(f.get('errors', []))} fatal={f.get('fatal')}")
    for n, w in results["watch"].items():
        lines.append(f"watch {n}: polls={len(w.get('polls', []))} errors={len(w.get('errors', []))} fatal={w.get('fatal')}")
    for n, s in results["sends"].items():
        lines.append(f"send {n}: tx={s.get('tx')} receipt_ms={s.get('receipt_ms')} finalized_ms={s.get('finalized_ms')} "
                     f"skipped={s.get('skipped')} error={s.get('error') or s.get('finalized_error')}")
    for n, c in results["controls"].items():
        lines.append(f"controls {n}: fatal={c.get('fatal')} errors={len(c.get('errors', []))}")
    with open(os.path.join(out_dir, "log.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    sys.exit(main())
