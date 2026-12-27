"""Score every system on the 80 test pages. One command, no GPU, about a minute:

  python eval/score.py                 all tables
  python eval/score.py --errors NAME   every wrong question of one system, with what was printed and what was read
  python eval/score.py --photos        the same pages as phone photos (see eval/make_photos.py)
  python eval/score.py --practice      the 16 practice pages, on which prompts and checks were tuned
  python eval/score.py --fresh         one page from each of 24 new papers, drawn, typed and run once after the test set had been looked at and faults had been repaired
  python eval/score.py --others        a second set: one page from each of 20 papers of other exams, most of them answered in writing

What counts: a question is READ RIGHT when every word, number and sign of its text, of its four options and of the
directions, passage or data printed above it is there, in the printed order. A passage for several questions counts
with the first of them. Typography nobody hears is ignored (see boltaparcha/bare.py). The same function
judges every system (boltaparcha/compare.py). Raw outputs are in eval/outputs, the key is in eval/key.
"""
import argparse, collections, glob, json, os, random, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from boltaparcha.bare import code_grid
from boltaparcha.compare import judge, tokens


def kind_of(group, q=None, both=False):
    if group == "Other exams":
        return "Multiple choice" if q["options"] else "In writing, both languages on the page" if both else "In writing, English page"
    if "mathematics" in group:
        return "Mathematics"
    if "English" in group:
        return "English"
    if group.endswith("engineering"):
        return "Engineering"
    return "General studies"


SETS = {"test": "testset.json", "practice": "devset.json", "others": "others.json", "fresh": "fresh.json"}


def load_set(which="test"):
    d = json.load(open(os.path.join(HERE, SETS[{False: "test", True: "practice"}.get(which, which)]), encoding="utf-8"))
    return [(f"{p['id']}-p{x['en']:03d}", p) for p in d["papers"] for x in p["drawn"]]


def printed(q):
    """The question as it stands on the page, without the parts that are only a drawing (the key describes these in words)."""
    parts = [q["text"]] + [q["options"].get(o, "") for o in "abcde"] + [q.get("after", "")]
    return "\n".join(p for p in parts if p.strip() and not p.strip().startswith("[figure]") or "\n" in p.strip())


def side_by_side(text):
    """Two lists beside each other can be read row by row, or first the left one and then the right one, with both headings first or each above its list."""
    lines = text.split("\n")
    at = [i for i, l in enumerate(lines) if l.count("|") == 1]
    if len(at) < 4 or at[-1] - at[0] + 1 != len(at):
        return [text]
    left, right = zip(*(lines[i].split("|") for i in at))
    k = next((i for i, l in enumerate(left) if re.match(r"\s*A\s*[.)]", l)), 0)
    top, end = lines[:at[0]], lines[at[-1] + 1:]
    return ["\n".join(top + [x.strip() for x in block] + end) for block in ([*left, *right], [*left[:k], *right[:k], *left[k:], *right[k:]])] + [text]


def forms(q, passage=""):
    """What counts as reading the question in the printed order. Three kinds of questions have more than one such order: parts of a sentence
    with the letters P, Q, R, S beneath them (letter first, part first and row by row are all accepted), and choices that stand inside the
    lines of a passage (the words that go on in the line may follow option (a), as they do in print)."""
    gap = re.search(rf"_+\(?{q.get('n')}\)?_+([^_]*)", passage)
    if gap and not q["text"].strip() and q["options"].get("a"):
        words = gap[1].split()                                     # as many of them as stand in the same line; the others follow below the options
        return [printed(q)] + [printed({**q, "options": {**q["options"], "a": " ".join([q["options"]["a"], *words[:k]])}, "after": " ".join(words[k:])}) for k in range(len(words) + 1)]
    grids = [code_grid(q["options"].get(o, "")) for o in "abcd"]
    if all(grids):                                                 # A B C D stands above 2 4 1 3 in print: letter by letter, line by line, and the figures alone are all accepted
        pairs = [" ".join(f"{x} {y}" for x, y in zip("ABCDE", g.split())) for g in grids]
        rows = [" ".join("ABCDE"[:len(g.split())]) + " " + g for g in grids]
        return [form for t in side_by_side(q["text"]) for form in (printed({**q, "text": t}), *(printed({**q, "text": t, "options": dict(zip("abcd", o))}) for o in (grids, pairs, rows)))]
    m = re.fullmatch(r"(?s)(.*?)\[P\] (.*?) \[Q\] (.*?) \[R\] (.*?) \[S\] ([^\n]*)(.*)", q["text"])
    if not m:
        return [printed(q)]
    head, a, b, c, d, tail = m.groups()
    orders = [f"{a} (P) {b} (Q) {c} (R) {d} (S)", f"{a} {b} (P) (Q) {c} {d} (R) (S)", f"{a} {b} {c} {d} (P) (Q) (R) (S)"]
    return [printed(q)] + [printed({**q, "text": head + o + tail}) for o in orders]


def fairest(q, said, numbers, passage=""):
    """The judgement for the order that suits the system best."""
    return min((judge(f, said, numbers) for f in forms(q, passage)), key=lambda r: (["right", "slip", "wrong"].index(r["level"]), len(r["errors"])))


_SUM = re.compile(r"[ \t]*\d+\s*×\s*\d+\s*=\s*\d+(?=\s*(?:\n|$))")


def marks_in_place(q, said, numbers):
    """Papers that are answered in writing print the marks at the right edge: "10" behind a part, "10×5=50" behind the line above the parts.
    They are judged apart from the words: are they read, and heard right behind them? None where no marks are printed."""
    before = q.get("before", "").strip()
    asked = [(printed(q), q["marks"])] * bool(q.get("marks")) + [(_SUM.sub("", before), m.group().strip()) for m in [_SUM.search(before)] if m and _SUM.sub("", before).strip()]
    if not asked:
        return None
    last = lambda t: " ".join(t.split()[-6:])                      # the last words before the marks; an error further up has nothing to do with them
    return all(any(judge(last(words) + " " + form, said, numbers)["level"] == "right" for form in (marks, f"({marks})", f"[{marks}]")) for words, marks in asked)


def spoken(out):
    """Everything a system says for a page, as one text. A structured output is read out question by question."""
    if "questions" not in out:
        return out["text"]
    lines = []
    for q in out["questions"]:
        lines += [q.get("before", ""), q.get("text", "")] + [q.get("options", {}).get(o, "") for o in "abcde"] + [q.get("after", "")]
    return "\n".join(x for x in lines if x)


OUTPUTS = "outputs"                 # or "outputs_photos"


def load_output(system, page):
    base = os.path.join(HERE, OUTPUTS, system, page)
    if os.path.exists(base + ".json"):
        return json.load(open(base + ".json", encoding="utf-8"))
    if os.path.exists(base + ".txt"):
        # Plain-text OCR records use the same Unicode escape for U+2014 as the JSON records.
        return {"text": open(base + ".txt", encoding="utf-8").read().replace(r"\u2014",chr(8212))}
    return None


def has_pages(system, pages):
    return any(load_output(system, p) for p, _ in pages)


def run(system, pages):
    """One row per question: level, errors, and whether the system warns the student about this question."""
    rows = []
    for page, paper in pages:
        key = json.load(open(os.path.join(HERE, "key", page + ".json"), encoding="utf-8"))
        out = load_output(system, page)
        said = tokens(spoken(out)) if out else []
        numbers, passage = [q["n"] for q in key["questions"] if q["n"]], ""
        flags = {q.get("n") or 0: q.get("sure", True) for q in (out or {}).get("questions", [])}      # 0: parts of a question whose number stands on the page before
        for q in key["questions"]:
            if q["n"] is None:
                continue
            shared = (q.get("before") or "").strip()
            shared = _SUM.sub("", shared).strip() if "marks" in q else shared
            passage = shared or passage
            r = fairest(q, said, numbers, passage)
            if shared:                                      # laid along the page by itself, since the question number stands in between
                inside = not q["text"].strip() and re.search(rf"_+\(?{q['n']}\)?_+", shared)      # the choices stand inside the passage: what follows them is judged with them
                b = judge(shared[:inside.start()] if inside else shared, said, numbers)
                r = {"level": max(r["level"], b["level"], key=["right", "slip", "wrong"].index), "errors": b["errors"] + r["errors"]}
            rows.append({"page": page, "paper": paper["id"], "n": q["n"], "letter": q.get("letter", ""), "kind": kind_of(paper["group"], q, paper["drawn"][0].get("both", False)), "figure": bool(q["figure"].strip()),
                         "formula": "$" in printed(q), "shared": bool(shared), "level": r["level"], "errors": r["errors"], "marks": marks_in_place(q, said, numbers) if "marks" in q else None, "sure": flags.get(q["n"], True), "read": out is not None})
    return rows


def interval(rows, value, n=2000):
    """95 % interval by drawing whole papers again, since questions of one paper are alike."""
    by = collections.defaultdict(list)
    for r in rows:
        by[r["paper"]].append(value(r))
    papers = sorted(by)
    rng = random.Random(7)
    sums = {p: (sum(by[p]), len(by[p])) for p in papers}
    got = []
    for _ in range(n):
        a = b = 0
        for _ in papers:
            s, m = sums[papers[int(rng.random() * len(papers))]]
            a += s; b += m
        got.append(100 * a / b)
    got.sort()
    return got[int(0.025 * n)], got[int(0.975 * n)]


def pct(rows, value):
    return 100 * sum(value(r) for r in rows) / len(rows) if rows else float("nan")


TABLES = []                         # everything that was printed as a table: (title, head, lines), for evaluate.py --readme


def table(head, lines, title=""):
    TABLES.append((title, head, lines))
    w = [max(len(str(x[i])) for x in [head] + lines) for i in range(len(head))]
    fmt = lambda x: "  ".join(str(c).ljust(w[i]) if i == 0 else str(c).rjust(w[i]) for i, c in enumerate(x))
    print(fmt(head)); print("  ".join("-" * k for k in w)); [print(fmt(x)) for x in lines]; print()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--errors"); ap.add_argument("--practice", action="store_true"); ap.add_argument("--others", action="store_true"); ap.add_argument("--fresh", action="store_true"); ap.add_argument("--photos", action="store_true"); ap.add_argument("--json")
    ap.add_argument("--only", help="names of systems, separated by commas")
    a = ap.parse_args(argv)
    global OUTPUTS
    OUTPUTS = "outputs_photos" if a.photos else "outputs"
    which = "practice" if a.practice else "others" if a.others else "fresh" if a.fresh else "test"
    pages = load_set(which)
    info = json.load(open(os.path.join(HERE, "systems.json"), encoding="utf-8"))
    names = [a.errors] if a.errors else [s for s in info if (not a.only or s in a.only.split(",")) and has_pages(s, pages)]
    result = {s: run(s, pages) for s in names}
    if a.errors:
        for r in result[a.errors]:
            if r["level"] != "right":
                print(f"{r['page']} Q{r['n']}{r['letter']} {r['level']}{'' if r['sure'] else ' (student is warned)'}")
                for e in r["errors"][:8]:
                    print(f"     {e['kind']}: printed [{e['printed'][:90]}] read [{e['read'][:90]}]")
        return
    n = len(next(iter(result.values()))) if result else 0
    title = f"{ {'practice': 'PRACTICE SET', 'others': 'SECOND SET, PAPERS OF OTHER EXAMS, MOST OF THEM ANSWERED IN WRITING', 'fresh': 'FRESH SET, RUN ONCE AFTER THE REPAIRS', 'test': 'TEST SET'}[which]}{', PHONE PHOTOS' if a.photos else ''}: {len(pages)} pages, {n} questions{' and parts of questions with marks of their own' if a.others else ''}, {len({p['id'] for _, p in pages})} papers"
    print("\n" + title + "\n")
    right = lambda r: r["level"] == "right"
    silent = lambda r: r["level"] == "wrong" and r["sure"]
    lines = []
    for s in names:
        rows = result[s]; lo, hi = interval(rows, right); l2, h2 = interval(rows, silent)
        lines.append([info[s]["name"], f"{pct(rows, right):.1f}", f"{lo:.0f} to {hi:.0f}", f"{pct(rows, lambda r: r['level'] != 'wrong'):.1f}",
                      f"{pct(rows, silent):.1f}", f"{l2:.0f} to {h2:.0f}", f"{pct(rows, lambda r: not r['sure']):.1f}"] + [f"{pct([r for r in rows if r['marks'] is not None], lambda r: r['marks']):.1f}"] * a.others)
    table(["% of questions", "read right", "95 % interval", "right or a slip", "wrong, student not told", "95 % interval", "announced as not sure"] + [f"marks in their place ({sum(r['marks'] is not None for r in next(iter(result.values()), []))})"] * a.others, lines, ({"others": "others", "fresh": "fresh"}.get(which, "main")) + ("-photos" if a.photos else ""))
    kinds = ["In writing, English page", "In writing, both languages on the page", "Multiple choice"] if a.others else ["General studies", "English", "Mathematics", "Engineering"]
    lines = [[info[s]["name"]] + [f"{pct([r for r in result[s] if r['kind'] == k], right):.1f}" for k in kinds]
             + [f"{pct([r for r in result[s] if r['formula']], right):.1f}", f"{pct([r for r in result[s] if r['figure']], right):.1f}", f"{pct([r for r in result[s] if r['shared']], right):.1f}"] for s in names]
    first = result[names[0]] if names else []
    table(["read right, by paper"] + [f"{k} ({sum(r['kind'] == k for r in first)})" for k in kinds]
          + [f"with formulas ({sum(r['formula'] for r in first)})", f"with a figure, text only ({sum(r['figure'] for r in first)})", f"with a passage or data above ({sum(r['shared'] for r in first)})"], lines, ({"others": "others-papers", "fresh": "fresh-papers"}.get(which, "papers")) + ("-photos" if a.photos else ""))
    ek = ["a number", "a sign or symbol", "a word", "a 'not' or 'only'", "missing words", "extra words", "scrambled or missing part"]
    lines = []
    for s in names:
        c = collections.Counter(k for r in result[s] if r["level"] == "wrong" for k in {e["kind"] for e in r["errors"]})
        lines.append([info[s]["name"]] + [c[k] for k in ek])
    table(["questions with this error"] + ek, lines, ({"others": "others-errors", "fresh": "fresh-errors"}.get(which, "errors")) + ("-photos" if a.photos else ""))
    if a.json:
        json.dump(result, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return result


if __name__ == "__main__":
    main()
