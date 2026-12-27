"""How well does the model read the Hindi pages of the practice papers? An experiment, not part of the converter.

  python runs/read_hindi.py --server http://localhost:8000/v1 --model bharatgenai/Patram1.5-7B --pages PAGES --out OUT
"""
import argparse, os, sys, time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [ROOT, os.path.join(ROOT, "runs"), os.path.join(ROOT, "eval")]
from boltaparcha import prompts as P
from boltaparcha.convert import _views
from boltaparcha.readings import Look, Readings
from run_pipeline import page_list, pictures

HINDI = ("This is one column of a page of a printed exam paper with multiple choice questions in Hindi. Read the questions from top to bottom in Hindi, "
         "in Devanagari letters. Do not translate anything. Leave out the page number, the booklet code at the bottom, stains and handwriting.\n\n" + P._FORM + "\n" + P._RULES)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--model", required=True); ap.add_argument("--pages", required=True); ap.add_argument("--out", required=True); ap.add_argument("--set", default="practice"); ap.add_argument("--cap", type=float, default=0)
    from engine import add_settings, reader
    add_settings(ap); a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    book = Readings(os.path.join(a.out, f"{a.set}.jsonl"), reader(a), pictures(a.pages), round(a.cap * 1e6))
    names = [p.twin for p in page_list(a.set) if p.twin]
    for name, prompt in (("hindi", HINDI), ("plain", P.PLAIN)):
        t = time.time(); jobs = [Look(n, prompt, box) for n in names for box in _views(book.geometry(n))]
        book.ask(jobs); print({"subset done": name, "pages": len(names), "looks": len(jobs), "seconds": round(time.time() - t, 1)}, flush=True)


if __name__ == "__main__":
    main()
