"""Draw a fresh set of multiple choice pages: two more papers from each kind of the first test set, one page from each paper.

  python eval/pick_fresh.py --pdf-dir <where to keep the PDFs> --img-dir <where to write page pictures>

The first test set was looked at, question by question, and faults of the converter were repaired after that. So it can no longer show
how the converter does on papers that nobody has looked at. This set can: the same official lists, shuffled with the same seed, are walked
down from where the first set stopped. It was drawn and its key was typed before any system had read these pages, and it is run once.
"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import pick_testset as T

PER_KIND, SEED = 2, 20261226


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--pdf-dir", required=True); ap.add_argument("--img-dir", required=True); a = ap.parse_args()
    os.makedirs(a.pdf_dir, exist_ok=True); os.makedirs(a.img_dir, exist_ok=True)
    used = {p["url"] for p in json.load(open(os.path.join(HERE, "testset.json"), encoding="utf-8"))["papers"]}
    strata, rows, skipped = T.draw(), [], []
    T.SEED = SEED                                                 # the pages are drawn anew
    for name, _, pool in strata:
        good = 0
        for r in pool:
            if good == PER_KIND:
                break
            if r["url"] in used:
                continue
            path = T.fetch(r["url"], a.pdf_dir)
            if not T.is_scan(path):
                skipped.append({"url": r["url"], "why": "not a scan: the PDF already holds real text"}); continue
            row = T.one_paper((0, name, r, path, a.img_dir, 1))
            if not row["drawn"]:
                skipped.append({"url": r["url"], "why": "no page with English questions was found"}); continue
            pid = f"Y{len(rows) + 1:02d}"
            for page in {d[side] for d in row["drawn"] for side in ("en", "hi") if d[side]}:
                os.replace(os.path.join(a.img_dir, f"00-p{page:03d}.jpg"), os.path.join(a.img_dir, f"{pid}-p{page:03d}.jpg"))
            rows.append({**row, "id": pid}); good += 1
            print(f"{pid} {row['year']} {name[:40]:40} {row['pages']:3} pages, drawn {row['drawn']}", flush=True)
    json.dump({"seed": SEED, "pages_per_paper": 1, "skipped": skipped, "papers": rows}, open(os.path.join(HERE, "fresh.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(rows)} papers, {sum(len(p['drawn']) for p in rows)} pages, {len(skipped)} papers skipped")


if __name__ == "__main__":
    main()
