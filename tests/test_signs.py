"""A minus sign that is lost in every look from afar, on the Hindi page as well, and seen only in the enlarged picture.
Real: Patram read option (a) of question 2 on a phone photo as 25/7 three times, and as -25/7 enlarged. python tests/test_signs.py"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ideal import P, Ideal
from test_gaps import read

LOST = re.compile(r"-(?=\s*(?:\\frac\{25\}\{7\}|25\s*/\s*7))")


class Faint(Ideal):
    """close: how many of the enlarged pictures of a question show it the sign."""
    def __init__(self, close=9):
        super().__init__(); self.close = close

    def read(self, jobs, max_tokens=0, temperature=0.0):
        out = super().read(jobs, max_tokens, temperature)
        for (look, prompt), r in zip(jobs, out):
            enlarged = prompt in (P.CLOSE, P.CLOSE_PART, P.NUMBERS_ONE) or prompt == P.CLOSE_AGAIN and self.close > 1
            if not enlarged:
                r["text"] = LOST.sub("", r["text"])
        return out


if __name__ == "__main__":
    right, good = {q["n"]: q for q in read(Ideal())}, {}
    assert right[2]["options"]["a"].startswith("$-") or right[2]["options"]["a"].startswith("-"), right[2]["options"]
    got = {q["n"]: q for q in read(Faint())}
    good["seen enlarged, twice: the sign is there, no warning"] = got == right
    got = {q["n"]: q for q in read(Faint(close=1))}
    good["seen enlarged only once: a warning"] = not got[2]["sure"] and all(got[n] == right[n] for n in right if n != 2)
    for name, ok in good.items():
        print(f"{name}: {'right' if ok else 'WRONG'}")
    sys.exit(not all(good.values()))
