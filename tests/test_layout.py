"""Pages that lie on their side or upside down, and open booklets. No model needed: python tests/test_layout.py"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from PIL import Image
from boltaparcha.__main__ import Layout, pictures
from boltaparcha.locate import find_questions
from boltaparcha.pages import booklet

PAPER = pictures(os.path.join(HERE, "..", "sample", "model-paper-scan.pdf"))
WANT = {3: 7, 5: 5, 7: 7, 9: 5}                       # questions on the English pages of our model paper


def check(name, images):
    t, layout = time.time(), Layout(images)
    got = {int(p.name): (len(find_questions(layout.picture(p.name))), p.twin) for p in layout.pages if not p.first}
    assert {n: k for n, (k, _) in got.items()} == WANT, (name, got)
    assert all(t == str(n - 1) for n, (_, t) in got.items()), (name, got)
    print(f"{name}: right, {time.time() - t:.0f} s")


if __name__ == "__main__":
    check("as scanned", PAPER)
    check("upside down", [p.rotate(180) for p in PAPER])
    check("on its side", [p.rotate(90, expand=True) for p in PAPER])
    check("on the other side", [p.rotate(270, expand=True) for p in PAPER])
    w, h = PAPER[0].size
    spreads = [PAPER[0]]                              # the cover alone, then two pages in each picture
    for a, b in zip(PAPER[1::2], PAPER[2::2]):
        s = Image.new("L", (2 * w, h), 225); s.paste(a, (0, 0)); s.paste(b, (w, 0)); spreads.append(s)
    check("open booklet", [half for s in spreads for half in booklet(s)])
