"""Fetch the page pictures of the test set (or of the practice set) from the official papers.

  python eval/get_pages.py --out pages              80 English test pages and the 52 Hindi pages that face them
  python eval/get_pages.py --out pages --practice   the 16 practice pages used while building
  python eval/get_pages.py --out pages --fresh      the 24 pages of new papers, with 14 Hindi ones
  python eval/get_pages.py --out pages --others     the 20 pages of the other exams, most of them answered in writing
  python eval/get_pages.py --out pages --whole 01   every page of one paper

The papers are downloaded from the commission's own site and checked against the fingerprints in testset.json.
They are not part of this repository.
"""
import argparse, hashlib, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import pymupdf
from PIL import Image
from pick_testset import fetch, page_picture


def save_page(doc, number, path):
    img = page_picture(doc[number - 1]).convert("L")
    if img.width > 2480:
        img = img.resize((2480, round(img.height * 2480 / img.width)), Image.LANCZOS)
    img.save(path, quality=88)


def one(job):
    paper, pdf_dir, out, whole = job
    for attempt in range(4):
        try:
            path = fetch(paper["url"], pdf_dir)
            break
        except Exception as e:
            if attempt == 3:
                return f"{paper['id']}: could not be downloaded ({e})"
            time.sleep(3 * (attempt + 1))
    blob = open(path, "rb").read()
    if hashlib.sha256(blob).hexdigest() != paper["sha256"]:
        return f"{paper['id']}: the file on the site is no longer the one we tested"
    doc = pymupdf.open(stream=blob, filetype="pdf")
    numbers = range(1, len(doc) + 1) if whole else sorted({n for d in paper["drawn"] for n in (d["en"], d["hi"]) if n})
    for n in numbers:
        f = os.path.join(out, f"{paper['id']}-p{n:03d}.jpg")
        if not os.path.exists(f):
            save_page(doc, n, f)
    return f"{paper['id']}: {len(numbers)} pages"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--pdf-dir", default=None)
    ap.add_argument("--practice", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--others", action="store_true")
    ap.add_argument("--whole", nargs="*", default=[])
    a = ap.parse_args()
    pdf_dir = a.pdf_dir or os.path.join(a.out, "pdf")
    os.makedirs(pdf_dir, exist_ok=True)
    os.makedirs(a.out, exist_ok=True)
    papers = json.load(open(os.path.join(HERE, "devset.json" if a.practice else "fresh.json" if a.fresh else "others.json" if a.others else "testset.json"), encoding="utf-8"))["papers"]
    if a.whole:
        papers = [p for f in ("testset.json", "devset.json", "fresh.json", "others.json") for p in json.load(open(os.path.join(HERE, f), encoding="utf-8"))["papers"] if p["id"] in a.whole]
    with ThreadPoolExecutor(4) as ex:
        for line in ex.map(one, [(p, pdf_dir, a.out, bool(a.whole)) for p in papers]):
            print(line, flush=True)


if __name__ == "__main__":
    main()
