"""A model that leaves whole questions out or repeats itself without end: do they come back? python tests/test_gaps.py"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ideal import P, ROOT, S, Ideal, Knowing
from boltaparcha.convert import Page, convert
from boltaparcha.gaps import unlooped
from boltaparcha.pages import prepare
from boltaparcha.pdf import pages, picture

PAGES = {str(i + 1): prepare(picture(p)) for i, p in enumerate(pages(os.path.join(ROOT, "sample", "model-paper-scan.pdf")))}


class Stuck(Ideal):
    """Repeats itself in the middle of question `at` as long as it sees the whole column."""
    def __init__(self, at):
        super().__init__(); self.at = at

    def read(self, jobs, max_tokens=0, temperature=0.0):
        out = super().read(jobs, max_tokens, temperature)
        for (look, prompt), r in zip(jobs, out):
            i = ("\n" + r["text"]).find(f"\n{self.at}. ")
            if prompt == P.TEXT_COLUMN and look.whole and i >= 0:
                r["text"], r["stop"] = r["text"][: i + 25] + " and so on" * 400, "length"
        return out


def read(model, measured={}):
    """The questions of the sample paper as this model brings them back. The pages are measured once."""
    with tempfile.TemporaryDirectory() as tmp:
        book = Knowing(os.path.join(tmp, "r.jsonl"), model, PAGES.get); book.pages.update(measured)
        res = convert([Page(str(i), str(i - 1)) for i in (3, 5, 7, 9)], book); measured.update(book.pages)
    return [{k: q[k] for k in ("n", "before", "text", "options", "sure")} for r in res.values() for q in r["questions"]]


if __name__ == "__main__":
    assert unlooped("1. A cat " + "and a dog " * 90).strip() == "1. A cat and a dog" and unlooped("4. 0.3333 and 0.6666") == "4. 0.3333 and 0.6666"
    right = read(Ideal()); assert [q["n"] for q in right] == list(range(1, 25)) and all(q["sure"] for q in right)
    order, bad = [n for left, right in S.PAGES for n in left + right], []
    gone = [(n,) for n in order] + [p for p in zip(order, order[1:])] + [tuple(left) for left, _ in S.PAGES] + [tuple(right) for _, right in S.PAGES] + [(19, 20, 21)]
    bad += [f"left out {g}" for g in gone if read(Ideal(gone=g)) != right]
    bad += [f"stuck at {n}" for n in order if read(Stuck(n)) != right]
    print(f"{len(gone)} times questions left out, {len(order)} times stuck:", "all questions came back" if not bad else bad)
    sys.exit(bool(bad))
