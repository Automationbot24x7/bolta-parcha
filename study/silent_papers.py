"""How many of the official past papers can a screen reader read at all?

The list official_papers.json holds everything linked on the commission's two pages of question papers on 24 December 2026:
2,138 entries, 2,122 of them PDFs, 16 recordings of dictations. This takes a seeded random sample of the PDFs,
opens each one in memory (nothing is kept on disk), and records whether the file holds
real text, whether the text is usable, and whether the file is tagged for screen readers.

Polite by design: a few downloads at a time, a size cap, no retries in a loop.
Results are appended one line per paper, so the script can be stopped and resumed.

  python study/silent_papers.py --n 60 --budget 55
"""
import argparse, json, os, random, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import pymupdf

HERE = os.path.dirname(os.path.abspath(__file__))
LIST = os.path.join(HERE, "official_papers.json")
OUT = os.path.join(HERE, "silent_papers.jsonl")
UA = {"User-Agent": "Mozilla/5.0 (accessibility study of public exam papers)"}
CAP = 60 * 1024 * 1024
lock = threading.Lock()


def look(url):
    rec = {"url": url}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
            size = int(r.headers.get("Content-Length") or 0)
            if size > CAP:
                return {**rec, "error": f"larger than cap ({size})"}
            blob = r.read(CAP + 1)
        doc = pymupdf.open(stream=blob, filetype="pdf")
        texts = [p.get_text().strip() for p in doc]
        joined = "".join(texts)
        plain = sum(c.isascii() and c.isalpha() for c in joined)
        rec.update(
            bytes=len(blob), pages=len(doc), chars=len(joined), ascii_letters=plain,
            pages_with_text=sum(len(t) > 40 for t in texts),
            bad_chars=sum(c == "\ufffd" or 0xE000 <= ord(c) <= 0xF8FF for c in joined),
            tagged="StructTreeRoot" in doc.xref_object(doc.pdf_catalog()),
            producer=(doc.metadata or {}).get("producer") or "",
        )
    except Exception as e:
        rec["error"] = f"{type(e).__name__}: {e}"[:160]
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--budget", type=float, default=55, help="stop starting new downloads after this many seconds")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    urls = {r["url"]: r["page"] for r in json.load(open(LIST, encoding="utf-8")) if r["url"].lower().endswith(".pdf")}
    order = sorted(urls)
    random.Random(a.seed).shuffle(order)
    done = set()
    if os.path.exists(OUT):
        done = {json.loads(l)["url"] for l in open(OUT, encoding="utf-8")}
    todo = [u for u in order[: a.n] if u not in done]
    t0 = time.time()

    def job(u):
        if time.time() - t0 > a.budget:
            return None
        rec = look(u)
        rec["group"] = urls[u]
        with lock, open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        return rec

    with ThreadPoolExecutor(a.workers) as ex:
        for _ in as_completed([ex.submit(job, u) for u in todo]):
            pass
    rows = [json.loads(l) for l in open(OUT, encoding="utf-8")]
    ok = [r for r in rows if "error" not in r]
    silent = [r for r in ok if r["pages_with_text"] == 0]
    tagged = [r for r in ok if r["tagged"]]
    print(f"looked at {len(ok)} papers, {sum(r['pages'] for r in ok)} pages ({len(rows) - len(ok)} could not be opened)")
    print(f"no text on any page: {len(silent)} of {len(ok)}")
    print(f"some text: {len(ok) - len(silent)}; tagged for screen readers: {len(tagged)}")
    print(f"{time.time() - t0:.0f} s, {sum(r['bytes'] for r in ok) / 1e6:.0f} MB read in total")


if __name__ == "__main__":
    main()
