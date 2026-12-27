"""How bad may a copy be?  Our own model paper as a copy of a copy, scanned ever more coarsely, and as a phone photo (sample/copies).

  python eval/copies.py [--errors]      judges the finished exam that comes out of each of them, question by question

Stricter than eval/score.py: here the text must stand under its own number. A question that is missing, or that nobody
printed, counts as wrong. What the paper really says is known, because we wrote it (sample/make_sample.py)."""
import os, shutil, sys, tempfile, warnings
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, "tests"), os.path.join(ROOT, "sample")]
import score
from boltaparcha.compare import tokens
from boltaparcha.convert import COARSE

COPIES = [("copyA", "photocopy, 110 dpi"), ("copyB", "photocopy, 84 dpi"), ("copyC", "photocopy, 72 dpi"), ("copyD", "photocopy, 60 dpi"), ("copyE", "photocopy, 50 dpi"), ("photo", "phone photo (made by a program)")]
HEAD = ["copy", "height of a line, pixels", "right", "a slip", "wrong, with a warning", "not shown", "wrong, student not told", "questions nobody printed, without a warning"]


def exam_of(name, engine=None):
    from boltaparcha.__main__ import make_exam, pictures
    from boltaparcha.convert import Plan
    from boltaparcha.readings import Readings
    with tempfile.TemporaryDirectory() as tmp:                # the stored answers stay as they are
        path = os.path.join(tmp, "r.jsonl"); shutil.copy(os.path.join(HERE, "copies", name + ".jsonl"), path)
        pages = list(pictures(os.path.join(ROOT, "sample", "copies", name + ".pdf")))
        exam, facts = make_exam(pages, Readings(path, engine, None), Plan())
    return exam["questions"], facts["not_read"], pages


def key():
    from boltaparcha.split import split_questions
    from ideal import question
    return {n: next(q for q in split_questions([question(n)]) if q["n"] == n) for n in range(1, 25)}


def height(pages):
    from boltaparcha.convert import print_height
    from boltaparcha.locate import printed_lines
    h = sorted(print_height({"lines": printed_lines(p)}) for p in pages[2::2])
    return f"{h[0]} to {h[-1]}" if h[0] < h[-1] else str(h[0])


def judged(questions, refused, true):
    """One row for every printed question: (number, level, warned, not shown, errors), and the questions that nobody printed."""
    from make_sample import PAGES
    mine, rows = {q["n"]: q for q in questions}, []
    page_of = {n: 3 + 2 * i for i, columns in enumerate(PAGES) for column in columns for n in column}      # after the cover: Hindi, English, Hindi, English
    for n, t in true.items():
        q = mine.get(n)
        if q is None:                                         # not in the exam: the first page of the exam says so when the scan was too coarse
            rows.append((n, "wrong", page_of[n] in refused, page_of[n] in refused, ["not in the exam"])); continue
        r = score.fairest(t, tokens(score.spoken({"questions": [{**q, "before": ""}]})), [n])
        rows.append((n, r["level"], not q["sure"], bool(q.get("unreadable")), r["errors"]))
    return rows, [q for n, q in mine.items() if n not in true]


def one_copy(job, engine=None):
    name, what = job
    warnings.filterwarnings("ignore")
    questions, refused, pages = exam_of(name, engine)
    rows, more = judged(questions, refused, key())
    count = lambda f: sum(map(f, rows))
    line = [what, height(pages), count(lambda r: r[1] == "right"), count(lambda r: r[1] == "slip"), count(lambda r: r[1] == "wrong" and r[2] and not r[3]), count(lambda r: r[3]),
            count(lambda r: r[1] == "wrong" and not r[2]), sum(q["sure"] for q in more)]
    errors = [f"  {what}, question {n}: {level}, {'not shown' if hidden else 'warned' if told else 'NOT TOLD'}" + "".join(f"\n      printed {x['printed'][:90]!r} | read {x['read'][:90]!r}" for x in e[:3] if isinstance(x, dict))
              for n, level, told, hidden, e in rows if level != "right" and not hidden]
    return line, errors


def main(errors=False):
    print("HOW BAD MAY A COPY BE?  Our own model paper, 24 questions, as ever worse copies (sample/copies)\n")
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        done = list(pool.map(one_copy, [c for c in COPIES if os.path.exists(os.path.join(HERE, "copies", c[0] + ".jsonl"))]))
    if errors:
        print("\n".join(e for _, es in done for e in es), "\n")
    score.table(HEAD, [line for line, _ in done], "copies")


if __name__ == "__main__":
    main("--errors" in sys.argv)
