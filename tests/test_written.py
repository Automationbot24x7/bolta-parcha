"""Papers that are answered in writing: (a), (b), (c) are parts with marks, not four answers to choose from."""
import json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from boltaparcha.exam import join_pages
from boltaparcha.pages import PageInfo, in_two_languages
from boltaparcha.player import build
from boltaparcha.split import in_writing, split_questions

PARTS = """SECTION A

Q1. (a) Write a short note on the soils of the river plains. 8
(b) Discuss briefly how a farmer can keep the wind from carrying off the soil. 8
(c) Explain the work of a contour wall on a steep field. 8

Q2. (a) Draw a neat sketch of a small earth dam and name its parts. 10+10
(b) Find the capacity of the pond from the areas in this table : 20

| Contour (m) | Area (m²) |
|---|---|
| 241 | 210 |
| 242 | 280 |"""

FIRST = """1.(a) Explain how a phase locked loop works. 10
1.(b) Find the current in the circuit. $I$ is measured in amperes. 10
[figure]"""
NEXT = """1.(c) Derive the gain of the amplifier shown in the figure. 10
2.(a) State the first law and give one example from daily life. 20
2.(b) What is meant by a steady state ? 20"""

VERSES = """1. Comment in about 150 words each on the following : $10 \\times 2 = 20$

(a) The river goes, the bridge remains,
and neither asks the other why.

(b) All that the lamp could say of night
it said by going out.

2. Answer any two parts :

(a) "A bridge is a promise kept in stone." Discuss with reference to the poem. 15
(b) Compare the two speakers in the poem. 15"""

CHOICE = """7. Match the lists.
(a) The first body falls and the second one rests (5)
(b) Both bodies rest
(c) Both bodies fall
(d) Neither of them moves

8. Which one of the following sentences is correct ?
(a) How long are you waiting here ?
(b) How long have you been waiting here ?
(c) How long you have been waiting here ?
(d) How long you are waiting here ?"""


def pages(*texts):
    return join_pages([{"page": i + 1, "follows": i > 0, "questions": [{**q, "doubts": [], "witness": []} for q in split_questions(t)]} for i, t in enumerate(texts)])


def test_announced_parts():
    short = "1. Write notes on the following : 10×5=50\n(a) The delta of a river. 10\n(b) The shape of a dune. 10\n(c) The age of a tree. 10\n(d) The use of a map. 10"
    q, = pages(short)
    assert not q["sure"] and "announces 5 parts, and only 4" in q["doubts"][-1]["why"]
    q, = pages(short + "\n(e) The life of a pond. 10")
    assert q.get("sure", True) and not q["doubts"]


def test_parts_are_no_options():
    q = pages(PARTS)
    assert [x["n"] for x in q] == [1, 2] and not any(x["options"] for x in q)
    assert q[0]["text"].split("\n")[1] == "(b) Discuss briefly how a farmer can keep the wind from carrying off the soil. (8 marks)", q[0]["text"]
    assert "(10+10 marks)" in q[1]["text"] and "this table : (20 marks)" in q[1]["text"] and q[1]["text"].endswith("| 242 | 280 |"), q[1]["text"]


def test_parts_go_on_overleaf():
    q = pages(FIRST, NEXT)
    assert [x["n"] for x in q] == [1, 2], [x["n"] for x in q]
    assert [l[:3] for l in q[0]["text"].split("\n") if l.startswith("(")] == ["(a)", "(b)", "(c)"], q[0]["text"]
    assert "1.(" not in q[0]["text"] and "2.(" not in q[1]["text"] and "steady state ? (20 marks)" in q[1]["text"]


def test_verses():
    q = pages(VERSES)
    assert [x["n"] for x in q] == [1, 2] and not any(x["options"] for x in q)
    assert "(10 × 2 = 20 marks)" in q[0]["text"] and "The river goes, the bridge remains," in q[0]["text"], q[0]["text"]


def test_a_choice_stays_a_choice():
    assert not in_writing(CHOICE)
    q = pages(CHOICE)
    assert [len(x["options"]) for x in q] == [4, 4] and "marks" not in str(q)


def test_the_exam_page():
    q = [{**x, "sure": True} for x in pages(PARTS)]
    page = build({"title": "Written paper", "minutes": 180, "questions": q})
    assert page.count("<li data-s>") == 5 and '<span class="say">Part B</span>' in page, page.count("<li data-s>")
    assert page.count("<textarea id=\"w") == 2 and "radio buttons" not in page and "with a field for your answer" in page and "Enter to write" in page
    spoken = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S)[1])["questions"][0]["v"]["text"]
    assert spoken[1] == "Part B. Discuss briefly how a farmer can keep the wind from carrying off the soil. (8 marks)", spoken
    choice = build({"title": "A choice", "minutes": 60, "questions": [{**x, "sure": True} for x in pages(CHOICE)]})
    assert "the options are radio buttons" in choice and "A to D to answer" in choice and "<textarea id=\"w" not in choice


def test_two_languages_on_a_page():
    info = lambda *shares: [PageInfo(i, "text", "mixed", s, 30, 0.04, 1) for i, s in enumerate(shares)]
    assert in_two_languages(info(0.6, 0.62, 0.52, 0.46, 0.25, 0.55))
    assert not in_two_languages(info(0.9, 0.93, 0.1, 0.9, 0.05, 0.97, 0.12))            # Hindi and English pages in turn
    assert not in_two_languages(info(0.9, 0.95, 0.45, 0.9, 0.5, 0.97, 0.4))             # the same as a bad copy


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f(); print("ok", name)
