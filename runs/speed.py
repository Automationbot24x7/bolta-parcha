"""How long does it take? Measured with pages that this server has not seen before.

  python runs/speed.py --server http://localhost:8000/v1 --pages data/pages --name "Bolta Parcha" --machine "2 x Tesla T4" --weights /tmp/patram --out speed.json

20 of the 80 test pages go through together: that gives pages per minute. Then 5 other pages go through one after the other: that is
how long somebody waits for a single page. Both with the complete converter, and once more with one plain look at the whole page.
The time for loading the model is not counted, the time for cutting the pages is.
"""
import argparse, glob, json, os, statistics, subprocess, sys, tempfile, time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [ROOT, os.path.join(ROOT, "runs"), os.path.join(ROOT, "eval")]
from boltaparcha.convert import STEPS, convert
from boltaparcha.readings import Readings
from run_pipeline import page_list, pictures


def measure(pages, plan, engine, folder):
    """Seconds, looks and written tokens for these pages, with an empty file of readings."""
    with tempfile.TemporaryDirectory() as tmp:
        t, book = time.time(), Readings(os.path.join(tmp, "readings.jsonl"), engine, pictures(folder))
        convert(pages, book, plan)
        return time.time() - t, len(book.known), sum(r["tokens_out"] or 0 for r in book.known.values())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pages", required=True); ap.add_argument("--name", required=True); ap.add_argument("--machine", required=True); ap.add_argument("--weights", default=""); ap.add_argument("--out", default="speed.json")
    ap.add_argument("--model", default="patram"); ap.add_argument("--plans", default="full,plain")
    from engine import add_settings, reader
    add_settings(ap); a = ap.parse_args(); eng = reader(a); every = page_list("test")
    measure(page_list("practice")[:1], STEPS[0], eng, a.pages)                    # warm up
    rows = json.load(open(a.out)) if os.path.exists(a.out) else []
    for plan in [p for p in STEPS if p.name in a.plans.split(",")]:
        together, alone = every[::4], every[2::16]
        s, looks, tokens = measure(together, plan, eng, a.pages)
        single = [measure([p], plan, eng, a.pages)[0] for p in alone]
        used = subprocess.run("nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits", shell=True, capture_output=True, text=True).stdout.split()
        rows.append({"name": a.name, "plan": plan.name, "machine": a.machine, "weights_gb": round(sum(os.path.getsize(f) for f in glob.glob(os.path.join(a.weights, "*.safetensors"))) / 1e9, 2) if a.weights else None,
                     "memory_mb": [int(x) for x in used], "at_once": a.batch, "pages": len(together), "seconds": round(s, 1), "looks": looks, "tokens_out": tokens,
                     "one_page_seconds": round(statistics.median(single), 1), "one_page_all": [round(x, 1) for x in single]})
        print("RESULT speed", json.dumps(rows[-1]), flush=True); json.dump(rows, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
