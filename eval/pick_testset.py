"""Draw the test set: official objective papers, chosen by a fixed random seed, before any system is run.

  python eval/pick_testset.py --pdf-dir <where to keep the PDFs> --img-dir <where to write page pictures>

The PDFs come from the Union Public Service Commission's own pages (list in study/official_papers.json).
They are not copied into this repository: the script downloads them and checks their fingerprints.
"""
import argparse, hashlib, io, json, os, random, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import pymupdf
from PIL import Image
from boltaparcha.pages import PageInfo, sort_pages, twin_of

SEED = 20261224
UA = {"User-Agent": "Mozilla/5.0 (accessibility study of public exam papers)"}

# (name, number of papers to draw, exam name pattern, paper title pattern)
STRATA = [
    ("Civil Services prelims, general studies", 4, r"civil services.*prelim", r"paper\s*-?\s*I\b(?!I)"),
    ("Civil Services prelims, aptitude (CSAT)", 4, r"civil services.*prelim", r"paper\s*-?\s*II\b"),
    ("NDA, mathematics", 4, r"national defence", r"math"),
    ("NDA, general ability", 4, r"national defence", r"general ability|^gat$"),
    ("CDS, elementary mathematics", 4, r"combined defence", r"math"),
    ("CDS, general knowledge", 3, r"combined defence", r"knowledge"),
    ("CDS, English", 2, r"combined defence", r"english"),
    ("CAPF, general ability and intelligence", 4, r"armed police", r"intelligence"),
    ("Engineering Services prelims, general studies", 2, r"engineering services.*(prelim|stage)", r"general studies"),
    ("Engineering Services prelims, engineering", 4, r"engineering services.*(prelim|stage)", r"(civil|mechanical|electrical|electronics)"),
    ("Geo-Scientist prelims", 3, r"geo-scientist.*prelim", r"."),
    ("Medical Services", 2, r"medical services", r"."),
]
# papers opened while the idea was being explored: they form the development set, never the test set
SEEN = ["QP_CSP_2026_GENERAL_STUDIES_PAPER-I_25052026", "QP_CSP_2026_GENERAL_STUDIES_PAPER-II_25052026",
        "QP-NDA-NA-I-26-MATHEMATICS-130426", "QP-NDA-NA-I-26-GENERAL-ABILITY-TEST-130426",
        "QP-CDS-I-26-ELEMENTARY-MATHEMATICS-130426", "QP-CDS-I-26-GENERAL-KNOWLEDGE-130426", "QP-CDS-I-26-ENGLISH-130426",
        "QP-CAPF-Exam-2026-GENERAL-ABILITY-AND-INTELLIGENCE-200726", "paper-i-general-studies-and-engineering-aptitude.pdf",
        "paper-ii-electronics-and-telecommunication-engineering.pdf", "paper-ii-mechanical-engineering-1-1"]


def draw():
    rows = json.load(open(os.path.join(ROOT, "study", "official_papers.json"), encoding="utf-8"))
    seen_urls, frame = set(), []
    for r in rows:
        if r["url"] in seen_urls or any(s in r["url"] for s in SEEN):
            continue
        seen_urls.add(r["url"]); frame.append(r)
    rng = random.Random(SEED)
    out = []
    for name, n, ex, ti in STRATA:
        pool = sorted((r for r in frame if re.search(ex, r["exam"], re.I) and re.search(ti, r["title"].strip(), re.I if ti != r"paper\s*-?\s*I\b(?!I)" else re.I)
                       and "model" not in r["title"].lower()), key=lambda r: r["url"])
        rng.shuffle(pool)
        out.append((name, n, pool))
    return out


def fetch(url, pdf_dir):
    path = os.path.join(pdf_dir, url.split("/")[-1])
    if not os.path.exists(path):
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
            blob = r.read()
        with open(path + ".part", "wb") as f:
            f.write(blob)
        os.replace(path + ".part", path)
    return path


def is_scan(path):
    """True when the pages are pictures (one or several strips) that fill the page, so the paper has to be read by eye."""
    doc = pymupdf.open(path)
    full = 0
    for page in doc:
        area = page.rect.width * page.rect.height
        covered = sum(max(0, min(im["bbox"][2], page.rect.x1) - max(im["bbox"][0], page.rect.x0))
                      * max(0, min(im["bbox"][3], page.rect.y1) - max(im["bbox"][1], page.rect.y0))
                      for im in page.get_image_info())
        full += covered > 0.7 * area
    return full >= 0.8 * len(doc)


def page_picture(page, width=None):
    """The scan itself when the page is one picture, otherwise a 300 dpi rendering."""
    imgs = page.get_images(full=True)
    if len(imgs) == 1:
        raw = page.parent.extract_image(imgs[0][0])
        img = Image.open(io.BytesIO(raw["image"]))
        rect = page.rect
        if abs(img.width / img.height - rect.width / rect.height) < 0.03 and page.rotation == 0:
            return img
    pix = page.get_pixmap(dpi=300)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def small(page):
    pix = page.get_pixmap(dpi=110)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def one_paper(job):
    """Sort one paper's pages, draw the test pages with the paper's own seed, write their pictures."""
    k, name, r, path, img_dir, per_paper = job
    blob = open(path, "rb").read()
    doc = pymupdf.open(stream=blob, filetype="pdf")
    memo = path + ".pages.json"
    if os.path.exists(memo):
        info = [PageInfo(**x) for x in json.load(open(memo))]
    else:
        info = sort_pages([small(p) for p in doc])
        json.dump([x.as_dict() for x in info], open(memo, "w"))
    english = [p.index for p in info if p.script == "english" and p.kind == "text" and 0 < p.index < len(doc) - 1]
    rng = random.Random(f"{SEED}:{r['url']}")
    order = english[:]
    rng.shuffle(order)
    pid = f"{k:02d}"
    drawn = []
    for i in sorted(order[:per_paper]):
        t = twin_of(info, i)
        for j in [i] + ([t] if t is not None else []):
            out = os.path.join(img_dir, f"{pid}-p{j + 1:03d}.jpg")
            if not os.path.exists(out):
                img = page_picture(doc[j]).convert("L")
                if img.width > 2480:
                    img = img.resize((2480, round(img.height * 2480 / img.width)), Image.LANCZOS)
                img.save(out, quality=88)
        drawn.append({"en": i + 1, "hi": None if t is None else t + 1})
    return {"id": pid, "group": name, "exam": r["exam"].replace("\\u0026", "&"), "year": r["year"], "title": r["title"].strip().replace("\\u0026", "&"),
            "url": r["url"], "sha256": hashlib.sha256(blob).hexdigest(), "pages": len(doc),
            "has_text": any(len(p.get_text().strip()) > 40 for p in doc),
            "scripts": "".join({"english": "e", "hindi": "h", "mixed": "m", "none": "."}[p.script] for p in info),
            "drawn": drawn, "reserve": [i + 1 for i in order[per_paper:per_paper + 3]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", required=True)
    ap.add_argument("--img-dir", required=True)
    ap.add_argument("--pages", type=int, default=2, help="English question pages drawn per paper")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only-download", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.pdf_dir, exist_ok=True); os.makedirs(a.img_dir, exist_ok=True)
    strata = draw()
    for name, n, pool in strata:
        print(f"{name}: {n} of {len(pool)}")
    t0 = time.time()
    chosen, skipped = [], []

    def fill(stratum):
        """Walk down the shuffled list until n scanned papers are found; a paper that is real text is skipped and noted."""
        name, n, pool = stratum
        good, skip = [], []
        for r in pool:
            if len(good) == n:
                break
            try:
                path = fetch(r["url"], a.pdf_dir)
            except Exception as e:
                skip.append({"url": r["url"], "why": f"download failed: {type(e).__name__}"}); continue
            if is_scan(path):
                good.append((name, r, path, None))
            else:
                skip.append({"url": r["url"], "why": "not a scan: the PDF already holds real text"})
        return good, skip
    with ThreadPoolExecutor(a.workers) as ex:
        for good, skip in ex.map(fill, strata):
            chosen += good; skipped += skip
    got = chosen
    print(f"{len(got)} scanned papers, {len(skipped)} skipped, {time.time() - t0:.0f} s"); [print("  skipped", x["why"], x["url"].split("/")[-1]) for x in skipped]
    if a.only_download:
        return
    jobs = [(k + 1, n, r, p, a.img_dir, a.pages) for k, (n, r, p, e) in enumerate(got) if not e]
    from multiprocessing import Pool
    with Pool(3) as pool:
        rows = []
        for row in pool.imap(one_paper, jobs):
            rows.append(row)
            print(f"{row['id']} {row['year']} {row['group'][:34]:34} {row['pages']:3} pages {row['scripts']}  drawn {[d['en'] for d in row['drawn']]}", flush=True)
    json.dump({"seed": SEED, "pages_per_paper": a.pages, "skipped": skipped, "papers": rows},
              open(os.path.join(HERE, "testset.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(rows)} papers, {sum(len(r['drawn']) for r in rows)} English pages, "
          f"{sum(d['hi'] is not None for r in rows for d in r['drawn'])} with a Hindi twin, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
