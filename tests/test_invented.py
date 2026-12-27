"""A model that cannot read a page makes up questions that sound right. Do they stay out of the exam? python tests/test_invented.py

This is how Patram behaves on a copy of a copy of a copy: "What is the value of x in the equation 2x + 3 = 7?" with four
options, again and again, nearly the same with every look."""
import os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ideal import P, Ideal
from test_gaps import read
from boltaparcha.convert import Page, Plan, read_page
from boltaparcha.player import warning
from boltaparcha.speak import Page as SpeechPage

ASK = ("What is the value of ${v}$ in the equation ${a}{v} + {b} = {c}$ ?", "The sum of the first ${a}$ natural numbers is ${c}$. What is ${v}$ ?")


class Inventing(Ideal):
    """On page 5 it sees nothing. plain: what it says to the plain sentence, "other" questions, "nothing" or the "same" kind; endless: it does not stop."""
    def __init__(self, plain="other", endless=False, seed=1):
        super().__init__(); self.plain, self.endless, self.rng = plain, endless, random.Random(seed)

    def made_up(self, n, kind):
        r = self.rng
        return f"{n}. " + ASK[kind].format(v=r.choice("xyzw"), a=r.randint(2, 9), b=r.randint(1, 9), c=r.randint(10, 99)) + "\n" + "".join(f"({o}) {r.randint(1, 30)}\n" for o in "abcd")

    def read(self, jobs, max_tokens=0, temperature=0.0):
        out = super().read(jobs, max_tokens, temperature)
        for (look, prompt), r in zip(jobs, out):
            if look.page != "5" or prompt == P.FIGURE:
                continue
            if prompt == P.PLAIN:
                r["text"] = "\n".join(self.made_up(n, self.plain == "other") for n in range(8, 13)) if self.plain != "nothing" else "The page shows a list of words and a table with numbers."
            else:
                asked = [int(l.split(".")[0]) for l in r["text"].split("\n") if l[:1].isdigit() and "." in l[:3] and int(l.split(".")[0]) > 7] or [8]
                r["text"] = "\n".join(self.made_up(n, 0) for n in asked + (list(range(asked[-1] + 1, asked[-1] + 40)) if self.endless and look.whole else []))
                r["stop"] = "length" if self.endless and look.whole else "stop"
        return out


NUMBERS = """31. A coin is thrown three times. The number of possible results is ____.
32. The area of a square is 49 square metres. Its side, in metres, is ____.
33. Which of these is a prime number?
(a) 21 (b) 27 (c) 29 (d) 33"""


class OnePage:
    """A page with two questions that are answered with a number, and what stands where on it."""
    def geometry(self, name):
        return {"size": [1000, 1400], "columns": [[0, 0, 1000, 1400]], "extents": [[60, 700]], "spots": [[0, 0, 60, 1000, 240], [0, 0, 240, 1000, 420], [0, 0, 420, 1000, 700]]}


def options_added(close):
    """Asked for options, the model adds some to the questions that have none. close: does it do so again in the close looks?"""
    cut = {n: next(t for t in NUMBERS.replace("\n(a)", " (a)").split("\n") if t.startswith(str(n))) for n in (31, 32, 33)}
    more = " (a) 1 (b) 2 (c) 3 (d) 4"
    page = read_page(Page("1"), Plan(), OnePage())
    looks = next(page)
    while True:
        out = []
        for look in looks:
            n = 31 if look.box and look.box[3] < 300 else 32 if look.box and look.box[3] < 500 else 33
            text = NUMBERS if look.prompt == P.PLAIN else "\n".join(cut[k] + more * (k < 33) for k in cut) if not look.box else cut[n] + more * (close and n < 33)
            out.append({"text": text, "stop": "stop", "low": []})
        try:
            looks = page.send(out)
        except StopIteration as end:
            return {q["n"]: q for q in end.value["questions"]}


DRAWN = """31. In the circuit shown, what is the current that the battery supplies?
[figure]
(a) 1 A (b) 2 A (c) 3 A (d) 4 A
32. The area of a square is 49 square metres. Its side, in metres, is ____.
33. Which of these is a prime number?
(a) 21 (b) 27 (c) 29 (d) 33"""


def drawing(described):
    """Every reading says that question 31 has a drawing. described: what the model answers when it is asked about the enlarged piece."""
    cut = {31: DRAWN.split("\n32.")[0], 32: "32." + DRAWN.split("\n32.")[1].split("\n33.")[0], 33: "33." + DRAWN.split("\n33.")[1]}
    page = read_page(Page("1"), Plan(), OnePage())
    looks = next(page)
    while True:
        out = []
        for look in looks:
            n = 31 if look.box and look.box[3] < 300 else 32 if look.box and look.box[3] < 500 else 33
            out.append({"text": described if look.prompt == P.FIGURE else cut[n] if look.box else DRAWN, "stop": "stop", "low": []})
        try:
            looks = page.send(out)
        except StopIteration as end:
            return next(q for q in end.value["questions"] if q["n"] == 31)


if __name__ == "__main__":
    right, bad = {q["n"]: q for q in read(Ideal())}, []
    for plain in ("other", "nothing", "same"):
        for endless in (False, True):
            got = {q["n"]: q for q in read(Inventing(plain, endless))}
            name = f"plain reading: {plain}{', without end' if endless else ''}"
            hurt = [n for n in right if not 8 <= n <= 12 and got.get(n) != right[n]]
            told = [n for n in range(8, 13) if n in got and not got[n]["sure"]]
            shown = [n for n, q in got.items() if "What is" in q["text"] and (n > 24 or 8 <= n <= 12)]
            print(f"{name}: shown although made up {shown}, warned {told}, other questions changed {hurt}, too many {[n for n in got if n > 24]}")
            silent = [n for n in shown if got[n]["sure"]]
            bad += [name] if silent or hurt or [n for n in got if n > 24] or plain != "same" and shown else []
    for close in (False, True):
        got = options_added(close)
        kept = [n for n in (31, 32) if got[n]["options"] and got[n]["sure"] or not close and (got[n]["options"] or not got[n]["sure"])]
        print(f"options added to two questions that have none{', in the close looks as well' if close else ''}: left in without a word {kept}, the real ones {''.join(got[33]['options'])}")
        bad += ["options"] if kept or len(got[33]["options"]) != 4 or not got[33]["sure"] else []
    real = drawing('The drawing is an electrical circuit. It shows a battery labeled "12 V" and a resistor labeled "4 Ω".')
    none = drawing('The image is a black-and-white photograph of a printed multiple-choice question on an exam paper. The text begins with the number "31".')
    page, heard = SpeechPage(), lambda q: " ".join(page.to_voice(q["text"], figure=q.get("figure", "")))
    good = {"a drawing is described, and the listener hears that nobody has checked it": real["sure"] and "Nobody has checked" in heard(real) and "4 Ω" in real["figure"],
            "a drawing that is not there is not described, and the listener is warned": not none["sure"] and "rawing" not in heard(none) and "drawing" in warning(none, page, set())}
    for name, ok in good.items():
        print(f"{name}: {'right' if ok else 'WRONG'}"); bad += [] if ok else [name]
    print("made-up questions, options and drawings stay out" if not bad else bad)
    sys.exit(bool(bad))
