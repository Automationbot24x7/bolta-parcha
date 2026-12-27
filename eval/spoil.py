"""What if the model fails outright? On every page one answer is thrown away, cut in half or doubled, and the converter has to notice.

  python eval/spoil.py [WAY ...]       seven ways, about seven minutes, no graphics card

It uses the stored answers for the 80 test pages. The new looks that the converter then asks for are not on file, and count as
empty answers. That is harder than life, where the model would read those places again."""
import json, os, random, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE, os.path.join(HERE, "..", "runs")]
import score
from boltaparcha.convert import STEPS, convert
from boltaparcha.readings import Readings
from run_pipeline import page_list, save

half = lambda t: len(t.split("\n")) // 2
first, last = (lambda t: "\n".join(t.split("\n")[:half(t)])), (lambda t: "\n".join(t.split("\n")[half(t):]))
WAYS = {                                                          # name: (which answer, what happens to it, in words)
    "column-missing": ("column", lambda t: "", "the answer for one column is missing"),
    "column-first-half": ("column", first, "the answer for one column stops halfway"),
    "column-second-half": ("column", last, "the answer for one column begins halfway"),
    "column-twice": ("column", lambda t: t + "\n" + t, "the answer for one column comes twice"),
    "page-missing": ("page", lambda t: "", "the answer for the whole page is missing"),
    "page-first-half": ("page", first, "the answer for the whole page stops halfway"),
    "page-second-half": ("page", last, "the answer for the whole page begins halfway")}


class Silence:
    """Stands in for the model: a new look brings nothing back."""
    def read(self, jobs, max_tokens=4096, temperature=0.0):
        return [{"text": "", "low": [], "stop": "stop"} for _ in jobs]


def spoiled(rows, kind, change):
    """The stored answers with one spoiled answer per page: a column drawn at random, or the plain reading of the whole page."""
    drawn, columns = random.Random(7), {}
    for i, r in enumerate(rows):
        if "text" in r and r["prompt"].startswith("This is one column"):
            columns.setdefault(r["page"], []).append(i)
    hit = {drawn.choice(v) for v in columns.values()}
    return [{**r, "text": change(r["text"]), "low": []} if "text" in r and (i in hit if kind == "column" else r["prompt"].startswith("Extract all text")) else r for i, r in enumerate(rows)]


def main():
    rows = [json.loads(l) for l in open(os.path.join(HERE, "readings", "patram", "test.jsonl"), encoding="utf-8")]
    full, pages, lines = next(p for p in STEPS if p.name == "full"), score.load_set("test"), []
    for name, (kind, change, words) in WAYS.items():
        if len(sys.argv) > 1 and name not in sys.argv[1:]:
            continue
        with tempfile.TemporaryDirectory() as d:
            book = os.path.join(d, "answers.jsonl")
            with open(book, "w", encoding="utf-8") as f:
                f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in spoiled(rows, kind, change))
            answers = Readings(book, Silence(), None)
            answers.cut = lambda look: None                       # nobody looks at the picture, so it is not needed
            save(convert(page_list("test"), answers, full), os.path.join(d, "patram_full"))
            score.OUTPUTS = d
            judged = score.run("patram_full", pages)
        silent = [r for r in judged if r["level"] == "wrong" and r["sure"]]
        lines.append([words, f"{score.pct(judged, lambda r: r['level'] == 'right'):.1f}", f"{score.pct(judged, lambda r: not r['sure']):.1f}", f"{len(silent)} of {len(judged)}"])
        print(words, "|", *lines[-1][1:], "|", ", ".join(f"{r['page']} question {r['n']}" for r in silent), flush=True)
    print()
    score.table(["what was done to the answers of the model", "read right, %", "announced as not sure, %", "wrong, student not told"], lines, "spoiled")


if __name__ == "__main__":
    main()
