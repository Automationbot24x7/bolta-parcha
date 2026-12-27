"""Draw a second, smaller set: one page from each of 20 papers of the exams that a large practice site does not have.

  python eval/pick_others.py --pdf-dir <where to keep the PDFs> --img-dir <where to write page pictures>

The best known multiple choice exams have been typed by practice sites. We looked at one of them (examsnet.com, 24 December 2026):
it lists the exams matched by TYPED below. All other papers on the two official pages can be drawn here, except papers in a language
other than English and Hindi, or about one, and the papers that were opened while the converter learned to read parts and marks (SEEN).
Most of them are answered in writing. The set was drawn, and its key was typed, before any system had read these pages.
"""
import argparse, hashlib, json, os, random, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import pymupdf
from PIL import Image
from boltaparcha.pages import in_two_languages, sort_pages, twin_of
from pick_testset import fetch, is_scan, page_picture, small

SEED, PAPERS = 20261225, 20
TYPED = re.compile(r"national defence|\bnda\b|naval academy|combined defence|\bcds|c\.d\.s|armed police|capf|cisf|industrial security|civil services.*prelim|prelim.*civil services|engineering service|medical", re.I)
LANGUAGE = re.compile(r"assamese|bengali|bodo|dogri|gujarati|hindi|kannada|kash?imiri|kashmiri|konkani|maithili|malayalam|manipuri|marathi|nepali|oriya|odia|punjabi|sanskrit|santh?ali|sindhi|tamil|telugu|urdu|"
                      r"arabic|persian|german|french|russian|chinese|pali", re.I)
SEEN = """agricultural-engineering-paper-i-1-1 electrical-engineering-paper-ii-9-1 zoology-paper-i-14-1 statistics-paper-i-23 essay-9 english-literature-paper-ii-2-1 chemical-engineering-paper-i-9-1
english-paper-ii-1-1""".split()


def population():
    rows = {r["url"]: r for r in json.load(open(os.path.join(HERE, "..", "study", "official_papers.json"), encoding="utf-8")) if r["url"].lower().endswith(".pdf")}
    other = [r for r in rows.values() if not TYPED.search(r["exam"])]
    free = [r for r in other if not LANGUAGE.search(r["title"])]
    return len(rows), len(other), sorted((r for r in free if r["url"].split("/")[-1][:-4] not in SEEN + MORE), key=lambda r: r["url"]), len(free)


MORE = json.load(open(os.path.join(HERE, "others_seen.json"), encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--pdf-dir", required=True); ap.add_argument("--img-dir", required=True); a = ap.parse_args()
    os.makedirs(a.pdf_dir, exist_ok=True); os.makedirs(a.img_dir, exist_ok=True)
    everything, other, pool, free = population()
    print(f"{everything} papers, {other} of them from exams that are not on the practice site, {free} of these not about a language")
    random.Random(SEED).shuffle(pool)
    out, skipped = [], []
    for r in pool:
        if len(out) == PAPERS:
            break
        path = fetch(r["url"], a.pdf_dir); blob = open(path, "rb").read(); doc = pymupdf.open(stream=blob, filetype="pdf")
        if not is_scan(path) or any(len(p.get_text().strip()) > 40 for p in doc):
            skipped.append({"url": r["url"], "why": "the PDF already holds text"}); continue
        info = sort_pages([small(p) for p in doc]); both = in_two_languages(info)
        english = [p.index for p in info if p.kind == "text" and p.index and (both or p.script != "hindi" or sum(q.script == "english" for q in info) < 0.2 * len(info))]
        if not english:
            skipped.append({"url": r["url"], "why": "one page only"}); continue
        i = random.Random(f"{SEED}:{r['url']}").choice(english); pid = f"X{len(out) + 1:02d}"; t = None if both else twin_of(info, i)
        for j in [i] + ([t] if t is not None else []):
            img = page_picture(doc[j]).convert("L"); img = img if img.width <= 2480 else img.resize((2480, round(img.height * 2480 / img.width)), Image.LANCZOS)
            img.save(os.path.join(a.img_dir, f"{pid}-p{j + 1:03d}.jpg"), quality=88)
        clean = lambda s: s.split('","')[0].strip().replace("\\u0026", "&")
        out.append({"id": pid, "group": "Other exams", "exam": clean(r["exam"]), "year": r["year"], "title": clean(r["title"]), "url": r["url"], "sha256": hashlib.sha256(blob).hexdigest(), "pages": len(doc),
                    "drawn": [{"en": i + 1, "hi": None if t is None else t + 1, "both": both}]})
        print(pid, r["year"], out[-1]["exam"][:44], "|", out[-1]["title"][:44], "|", len(doc), "pages, drawn", i + 1, "both" if both else f"twin {t + 1}" if t is not None else "", [round(p.hindi_share, 1) for p in info][:14], flush=True)
    json.dump({"seed": SEED, "papers_on_the_official_pages": everything, "not_on_the_practice_site": other, "of_these_not_about_a_language": free, "skipped": skipped, "papers": out},
              open(os.path.join(HERE, "others.json"), "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
