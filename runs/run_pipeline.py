"""Let a model read the evaluation pages with the converter, step by step, and write every reading down.

  python runs/serve.py --model bharatgenai/Patram1.5-7B --cards 2 &
  python runs/run_pipeline.py --server http://localhost:8000/v1 --model bharatgenai/Patram1.5-7B --pages PAGES --set practice --out OUT

The graphics card is only needed here. eval/score.py and the ablation work from the readings file.
"""
import argparse, functools, json, os, sys, time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [ROOT, os.path.join(ROOT, "runs"), os.path.join(ROOT, "eval")]
from PIL import Image
from boltaparcha.convert import Page, Plan, STEPS, convert
from boltaparcha.pages import prepare
from boltaparcha.readings import Readings


def page_list(which):
    d = json.load(open(os.path.join(ROOT, "eval", {"practice": "devset.json", "others": "others.json", "fresh": "fresh.json"}.get(which, "testset.json")), encoding="utf-8"))
    return [Page(f"{p['id']}-p{x['en']:03d}", f"{p['id']}-p{x['hi']:03d}" if x.get("hi") else None, both=x.get("both", False)) for p in d["papers"] for x in p["drawn"]]


def pictures(folder, photos=False):
    """Pages as the converter gets them; with photos=True as phone photos (see eval/make_photos.py)."""
    @functools.lru_cache(maxsize=400)
    def get(name):
        img = Image.open(os.path.join(folder, name + ".jpg")).convert("L")
        if photos:
            from make_photos import photo
            img = photo(img, name)
        return prepare(img)
    return get


def save(results, folder):
    os.makedirs(folder, exist_ok=True)
    for name, r in results.items():
        qs = [{k: q.get(k) for k in ("n", "before", "text", "options", "after", "sure", "doubts", "figure") if q.get(k) not in (None, "", [])} | {"n": q["n"], "sure": q.get("sure", True)} for q in r["questions"]]
        with open(os.path.join(folder, name + ".json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump({"questions": qs}, f, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--model", required=True); ap.add_argument("--pages", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--set", default="practice", choices=["practice", "test", "fresh", "others"])
    ap.add_argument("--also", default="", help="extra plans: all looks twice at every question")
    ap.add_argument("--photos", action="store_true"); ap.add_argument("--cap", type=float, default=0, help="most megapixels of a picture"); ap.add_argument("--only", default="", help="run only these steps, for example full")
    from engine import add_settings, gpu_info, reader
    add_settings(ap); a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    eng = reader(a)
    print("loaded in", eng.load_seconds, "s on", gpu_info(), flush=True)
    what = a.set + ("-photos" if a.photos else "")
    book = Readings(os.path.join(a.out, f"{what}.jsonl"), eng, pictures(a.pages, a.photos), round(a.cap * 1e6))
    pages = page_list(a.set)
    plans = [p for p in STEPS if not a.only or p.name in a.only.split(",")] + [Plan("full-" + x, look_again=x) for x in a.also.split(",") if x]
    log = {"model": a.model, "set": what, "gpu": gpu_info(), "dtype": a.dtype, "load_seconds": eng.load_seconds, "pages": len(pages), "steps": []}
    for plan in plans:
        t, before = time.time(), len(book.known)
        res = convert(pages, book, plan)
        row = {"plan": plan.name, "new_looks": len(book.known) - before, "seconds": round(time.time() - t, 1), "questions": sum(len(r["questions"]) for r in res.values()),
               "not_sure": sum(not q["sure"] for r in res.values() for q in r["questions"])}
        log["steps"].append(row); print(row, flush=True)
        save(res, os.path.join(a.out, what + "-" + plan.name))
        json.dump(log, open(os.path.join(a.out, f"_run-{what}.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
