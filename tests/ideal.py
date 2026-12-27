"""A model that reads our sample paper without a mistake, made from the text the paper was typeset from.
It stands in for the real one wherever only the rest of the tool is to be tried."""
import os, re, sys, time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [ROOT, os.path.join(ROOT, "sample")]
import make_sample as S
from boltaparcha import prompts as P
from boltaparcha.readings import Readings

COVER = """MODEL PAPER
GENERAL ABILITY AND MATHEMATICS
Time allowed: 30 minutes. Maximum marks: 24
Instructions to the candidates
1. This booklet has 24 questions. Each question is printed in Hindi and in English.
2. Mark your answers on the answer sheet with a black pen.
3. One third of the marks is taken off for a wrong answer."""
DRAWING = ("A circuit diagram. A battery of 12 volts is connected to a resistor of 4 ohms. After it the wire divides into two branches, one with a resistor of 6 ohms "
           "and one with a resistor of 3 ohms. The branches join again and lead back to the battery.")
table = lambda rows: "\n".join("| " + " | ".join(str(c) for c in r) + " |" + ("\n|" + "---|" * len(r) if i == 0 else "") for i, r in enumerate(rows))
strip = lambda h: re.sub(r"<[^>]+>", "", re.sub(r"</(p|div)>", "\n", h)).strip()


def before(n):
    if n not in S.BEFORE:
        return ""
    t = strip(re.sub(r"<div class='o'[^>]*>\((\w)\)", r"(\1) ", S.BEFORE[n][0]))
    return t.replace("TABLE", "\n" + table([S.TABLE[0], *S.TABLE[1]])) + "\n"


def question(n, head=True):
    en, k, out = S.Q[n][0], 0, []
    for line in en[0].split("\n"):
        if line.startswith("# "):
            k += 1; out.append(f"{k}. {line[2:]}")
        elif line == "SVG":
            out.append("[figure]")
        elif line.startswith("PARTS "):
            out.append(" ".join(f"[{l}] {p.strip()}" for l, p in zip("PQRS", line[6:].split("/"))))
        else:
            out.append(line)
    if len(en) > 2:
        l1, s1, l2, s2, a, b, code = en[2]
        out += [table([(f"{l1} {s1}", f"{l2} {s2}"), *((f"{x}. {p}", f"{i}. {q}") for i, (x, p, q) in enumerate(zip("ABCD", a, b), 1))]), code, "A B C D"]
    return (before(n) if head else "") + f"{n}. " + "\n".join(out) + "\n" + "".join(f"({o}) {v}\n" for o, v in zip("abcd", en[1]))


def numbers(n):
    say = lambda t: " ".join(re.findall(r"\$[^$]+\$|\d+(?:[.,]\d+)*", t))
    return f"{n} | {say(S.Q[n][0][0])} | " + " | ".join(f"{o}: {say(v)}" for o, v in zip("abcd", S.Q[n][0][1]))


class Knowing(Readings):
    """Hands the model the look itself instead of a picture."""
    def cut(self, look):
        look = look.__class__(**look.__dict__)
        g = self.geometry(look.page)
        object.__setattr__(look, "spots", g["spots"]); object.__setattr__(look, "whole", look.box is None or list(look.box) in [list(b) for b in g["columns"]])
        return look


class Ideal:
    """spoil(look, prompt, text) may change an answer; wait: seconds for each answer; gone: questions that are left out when a whole column is read."""
    def __init__(self, wait=0.0, spoil=None, gone=()):
        self.wait, self.spoil, self.each, self.asked, self.gone = wait, spoil, lambda: None, 0, set(gone)

    def read(self, jobs, max_tokens=0, temperature=0.0):
        out = []
        for look, prompt in jobs:
            time.sleep(self.wait); self.asked += 1
            text = self.text(look, prompt)
            out.append({"text": self.spoil(look, prompt, text) if self.spoil else text, "stop": "stop", "tokens_in": 0, "tokens_out": 0, "low": []}); self.each()
        return out

    def text(self, look, prompt):
        if look.page.partition(":")[0] == "1":
            return COVER
        left, right = S.PAGES[(int(look.page.partition(":")[0]) - 2) // 2]
        if prompt == P.FIGURE:
            return DRAWING
        if prompt == P.PLAIN:
            return "\n".join(question(n) for n in left + right if n not in self.gone) + f"\n\nBP-MODEL-1\n\n{look.page}\n\n[P.T.O.]"
        if prompt in (P.NUMBERS, P.TEXT_COLUMN):
            ns = [n for n in (left if look.box[0] < 700 else right) if prompt == P.NUMBERS or n not in self.gone or not look.whole]
            tops = {n: spot for n, spot in zip(left + right, look.spots)}
            ns = [n for n in ns if look.whole or look.box[1] - 20 <= tops[n][2] < look.box[3] - 20]                              # a part of a column
            return "\n".join(numbers(n) if prompt == P.NUMBERS else question(n) for n in ns)
        near = min(range(len(look.spots)), key=lambda i: abs(look.spots[i][2] - look.box[1]) + 10 * abs(look.spots[i][1] - look.box[0]))       # a question cut out
        n = (left + right)[near]
        return numbers(n) if prompt == P.NUMBERS_ONE else before(n) if prompt == P.ABOVE else question(n, False)
