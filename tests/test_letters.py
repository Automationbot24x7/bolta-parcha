"""Letters beneath the parts of a sentence, numbers that are missing in the exam, and a scan that is too coarse to be read.   python tests/test_letters.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "eval")]
import score
from boltaparcha.compare import tokens
from boltaparcha.convert import print_height
from boltaparcha.exam import join_pages
from boltaparcha.player import build
from boltaparcha.split import lettered, one_form, split_questions

WANT = "[P] the old teacher [Q] who had lost her glasses [R] asked a boy [S] to read the notice"
SAME = ["the old teacher  who had lost her glasses\n   P         Q\nasked a boy  to read the notice\n  R        S",
        "the old teacher (P) who had lost her glasses (Q) asked a boy (R) to read the notice (S)",
        "the old teacher\n(P)\nwho had lost her glasses\n(Q)\nasked a boy  to read the notice\n(R) (S)", WANT]
LEFT = ["P. all are red\nQ. some are blue\nR. none is green", "The points P, Q and R lie on a line and PQ = 3.", "(P) one part (Q) next part (R) third part (S) last part"]


def question(n, page_options="abcd"):
    return {"n": n, "before": "", "text": f"What is {n} plus 1?", "options": {o: str(n + i) for i, o in enumerate(page_options)}, "doubts": [], "witness": [], "sure": True}


if __name__ == "__main__":
    for t in SAME:
        assert lettered(t) == WANT, (t, lettered(t))
    for t in LEFT:
        assert lettered(t) == t, lettered(t)
    q = split_questions("7. <u>the old teacher</u> <u>who had lost her glasses</u>\n(P) (Q)\n<u>asked a boy</u> <u>to read the notice</u>\n(R) (S)\n(a) S Q P R\n(b) P Q R S\n(c) Q S R P\n(d) R S P Q")[0]
    assert q["text"] == WANT, q
    lost = WANT.replace("[P] ", "").replace(" [Q]", " [P]").replace("[R]", "[Q]").replace(" [S] to read the notice", " to read the notice\n(R) (S)")
    assert one_form(lost, [WANT]) == WANT and one_form("something else", [WANT]) == "something else"
    for t in SAME[:2] + [WANT]:                                   # the judge accepts what is printed, in every order that the page allows
        assert score.fairest({"text": WANT, "options": {}}, tokens(t), [7])["level"] == "right", t
    assert score.fairest({"text": WANT, "options": {}}, tokens(SAME[1].replace("(P)", "(Q)", 1)), [7])["level"] == "wrong"
    print("letters beneath the parts of a sentence: right")

    pages = lambda *numbers: [{"page": 3 + i, "questions": [question(n) for n in ns], "follows": i > 0} for i, ns in enumerate(numbers)]
    exam = join_pages(pages([1, 2, 3], [4, 7, 8]))
    assert [q["n"] for q in exam] == list(range(1, 9)) and [q["n"] for q in exam if not q["sure"]] == [5, 6]
    page = build({"title": "T", "questions": exam, "notes": ["Page 9 of the scan could not be read."]})
    assert "This question was not found. The numbers that were read jump from 4 to 7." in page and "Page 9 of the scan could not be read." in page
    assert [q["n"] for q in join_pages(pages([1, 2, 3], [31, 32, 33]))] in ([1, 2, 3, 31, 32, 33], [1, 2, 3, 4, 5, 6])      # a new part, or misread numbers: nothing is filled in
    print("missing numbers: right")

    dust = [[y, y + 3, 6, 0] for y in range(0, 900, 5)]
    assert print_height({"lines": [dust + [[y, y + 24, 300, 1] for y in range(0, 900, 40)]]}) == 24 and print_height({}) == float("inf")
    print("height of the print, dust or not: right")
