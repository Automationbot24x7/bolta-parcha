"""The converter with a make-believe model: it reads from the answer key and makes mistakes on purpose.
Shows without a graphics card that the voting and the warnings do what they should."""
import glob, json, os, random, re, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from boltaparcha import prompts as P
from boltaparcha.check import neutral, part, same
from boltaparcha.compare import judge, printed_tokens
from boltaparcha.convert import Page, Plan, convert
from boltaparcha.readings import Readings


def key_pages():
    return {os.path.basename(f)[:-5]: json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(ROOT, "eval", "key", "*.json"))) if os.path.basename(f)[0] != "X"}      # the X pages are answered in writing


def write(q, slip=None):
    s = (q["before"] + "\n" if q["before"] else "") + (f"{q['n']}. " if q["n"] is not None else "") + q["text"] + "\n"
    s += "".join(f"({o}) {q['options'][o]}\n" for o in "abcd" if q["options"].get(o))
    return slip(s) if slip else s


class FakeModel:
    """Changes one digit in a share of the questions on the first look, and in another share on a close look."""

    def __init__(self, pages, first=0.2, close=0.05, seed=1):
        self.pages, self.first, self.close, self.rng, self.asked = pages, first, close, random.Random(seed), 0

    def slip(self, rate):
        def change(s):
            spots = [m.start() for m in re.finditer(r"(?<=[\s$({^])\d(?=[\s$)}])", s)][1:]
            if spots and self.rng.random() < rate:
                i = self.rng.choice(spots)
                s = s[:i] + str((int(s[i]) + self.rng.randint(1, 9)) % 10) + s[i + 1:]
            return s
        return change

    def answer(self, look):
        self.asked += 1
        qs = self.pages[look.page.removesuffix("-hindi")]["questions"]
        if look.prompt in (P.NUMBERS, P.NUMBERS_ONE):
            qs = qs if look.prompt == P.NUMBERS else [qs[look.box[0]]]
            say = lambda t: " ".join(re.findall(r"\$[^$]+\$|\d+(?:\.\d+)?", t))
            return "\n".join(f"{q['n']} | {say(q['text'])} | " + " | ".join(f"{o}: {say(q['options'].get(o, ''))}" for o in "abcd") for q in qs if q["n"] is not None)
        if look.prompt in (P.CLOSE, P.CLOSE_AGAIN):
            return write(qs[look.box[0]], self.slip(self.close))
        return "\n".join(write(q, self.slip(self.first)) for q in qs)


class FakeReadings(Readings):
    def __init__(self, model):
        super().__init__(os.devnull)
        self.model = model

    def geometry(self, page):
        qs = self.model.pages[page.removesuffix("-hindi")]["questions"]
        return {"size": [100, 100], "columns": [[0, 0, 100, 100]], "spots": [[0, i, 0, 0, 0] for i, q in enumerate(qs) if q["n"] is not None]}

    def ask(self, looks):
        for l in looks:
            if l.key not in self.known:
                self.known[l.key] = {"text": self.model.answer(l)}
        return [self.known[l.key] for l in looks]


def count(pages, result):
    wrong = told = right = 0
    for name, r in result.items():
        got = {q["n"]: q for q in r["questions"]}
        for q in pages[name]["questions"]:
            if q["n"] is None:
                continue
            g = got.get(q["n"])
            ok = g and all(same(p, part(g, p), part(q, p)) for p in ("text", "a", "b", "c", "d"))
            right += bool(ok)
            wrong += not ok and (not g or g["sure"])
            told += bool(g and not g["sure"])
    return right, wrong, told


def test_steps_help():
    pages = key_pages()
    res = {}
    for name, twins, plan in (("first look only", False, Plan(hindi=False, look_again="no", warn=False)), ("with the Hindi page", True, Plan()),
                              ("no Hindi page, look twice at everything", False, Plan(look_again="all"))):
        model = FakeModel(pages)
        r = convert([Page(n, n + "-hindi" if twins else None) for n in pages], FakeReadings(model), plan)
        res[name] = count(pages, r)
        print(f"{name}: right {res[name][0]}, wrong without a warning {res[name][1]}, warned {res[name][2]}, looks {model.asked}")
    assert res["with the Hindi page"][1] < res["first look only"][1] / 5
    assert res["no Hindi page, look twice at everything"][1] < res["first look only"][1] / 3


def test_every_step_runs(tmp="/tmp/bolta-test"):
    sys.path[:0] = [os.path.join(ROOT, "runs"), os.path.join(ROOT, "eval")]
    from boltaparcha.convert import STEPS
    from run_pipeline import save
    pages = dict(list(key_pages().items())[:6])
    for plan in STEPS + [Plan("full-all", look_again="all")]:
        r = convert([Page(n, n + "-hindi") for n in pages], FakeReadings(FakeModel(pages)), plan)
        assert all("sure" in q for x in r.values() for q in x["questions"])
        save(r, os.path.join(tmp, plan.name))
        assert len(os.listdir(os.path.join(tmp, plan.name))) == 6


if __name__ == "__main__":
    test_every_step_runs(os.path.join(os.environ.get("TEMP", "/tmp"), "bolta-test"))
    test_steps_help()
