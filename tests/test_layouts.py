"""How a plain reading of a whole page brings the papers of other boards: as tables, as one formula, list after list.   python tests/test_layouts.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from boltaparcha.settle import settle
from boltaparcha.split import split_questions

TABLE = """<table><tr><td>14</td><td><img alt="A prism"/>

Choose the correct colours.

<table><tr><th></th><th>Ray A</th><th>Ray B</th></tr><tr><td>A.</td><td>Blue</td><td>Red</td></tr><tr><td>B.</td><td>Green</td><td>Yellow</td></tr><tr><td>C.</td><td>Red</td><td>Violet</td></tr><tr><td>D.</td><td>Violet</td><td>Indigo</td></tr></table></td><td>1</td></tr><tr><td>15</td><td>Which of these is not done by worms in the soil?
A. They loosen it.
B. They mix it.
C. They let air in.
D. They paint it.</td><td>1</td></tr><tr><td colspan="3">Question No. 16 to 17 consist of two statements. Choose the right answer:
A. Both are true.
B. Both are false.
C. Only the first is true.
D. Only the second is true.</td></tr><tr><td>16</td><td>Assertion (A): Mirrors show a picture behind them.
Reason (R): Light turns back at a mirror.</td><td>1</td></tr></table>"""
FORMULA = r"""Q.1 Let <math>x > 0</math>. Then the area is

<math display="block">\begin{aligned} (A) \quad & \frac{31}{11x} & (B) \quad & \frac{9}{11x} \\ (C) \quad & -\frac{9}{11x} & (D) \quad & \frac{13}{11x} \end{aligned}</math>

Q.2 A coin is thrown. How likely is a head?
(A) 1 (B) 2 (C) 3 (D) 4"""
ALONE = """28

Attempt either option A or B.

3

29

Water is used by the leaves of the plants. How does it get there?

3"""
SUMMARY = """12. The value of the first sum is ____.

13. The value of the second sum is ____.

| Question | Options |
|---|---|
| Q.12 | (a) 1 (b) 2 (c) 3 (d) 4 |
| Q.13 | (a) 1 (b) 2 (c) 3 (d) 4 |"""
SIDE = "Match the lists.\n\n| List I | List II |\n|---|---|\n| (P) alpha equals | (1) 4 |\n| (Q) beta equals | (2) 5 |\n| | (3) 6 |\n\nThe correct option is"
AFTER = "Match the lists.\n\nList I\n\n(P) alpha equals\n(Q) beta equals\n\nList II\n\n(1) 4\n(2) 5\n(3) 6\n\nThe correct option is"

def test_reach():
    """For which questions do shared directions count? The wordings are those of real papers."""
    from boltaparcha.exam import reach
    for text, last in (("In the next item some parts of a sentence have been jumbled up.", 15), ("Consider the following for the next <i>five</i> (05) items that follow :", 19),
                       ("Read the following data for the two (02) items that follow :", 16), ("For the two items (02) that follow :", 16), ("For the next 2 (two) items :", 16),
                       ("the following 10 (ten) items :", 24), ("Each of the following items has four sentences", None), ("Question No. 14 to 20 : directions", 20),
                       ("Read the passage and answer the items that follow", None), ("- This section contains THREE (03) questions.\n- Each question has FOUR options.", 17)):
        assert reach(text, 15) == last, (text, reach(text, 15))
    print("how far directions reach: right")

def test_many():
    """A section in which more than one option can be right gets tick boxes; the next section does not."""
    from boltaparcha.exam import share
    o = {"a": "1", "b": "2", "c": "3", "d": "4"}
    ask = lambda n, before="": {"n": n, "before": before, "text": f"Which is prime ? ({n})", "options": dict(o), "doubts": []}
    q = share([ask(4), ask(5, "SECTION 2\n- This section contains TWO (02) questions.\n- ONE OR MORE THAN ONE of these four option(s) is(are) correct answer(s)."), ask(6),
               ask(7, "SECTION 3\n- This section contains TWO (02) questions.\n- ONLY ONE of these four options is the correct answer."), ask(8)])
    assert [bool(x.get("many")) for x in q] == [False, True, True, False, False], q
    print("more than one right option: right")


if __name__ == "__main__":
    q = split_questions(TABLE)
    assert [x["n"] for x in q] == [14, 15, 16] and len(q[0]["options"]) == len(q[1]["options"]) == 4 and q[1]["options"]["d"] == "They paint it.", q
    assert q[2]["before"].startswith("Question No. 16 to 17") and not q[2]["options"] and q[2]["text"].endswith("mirror."), q[2]
    print("a paper printed as a table: right")
    q = split_questions(FORMULA)
    assert q[0]["options"] == {"a": r"$\frac{31}{11x}$", "b": r"$\frac{9}{11x}$", "c": r"$-\frac{9}{11x}$", "d": r"$\frac{13}{11x}$"} and [x["n"] for x in q] == [1, 2], q
    print("four options in one formula: right")
    assert [x["n"] for x in split_questions(ALONE)] == [28, 29], split_questions(ALONE)
    print("numbers alone on a line: right")
    q = split_questions(SUMMARY)
    assert [(x["n"], x["options"]) for x in q] == [(12, {}), (13, {})] and "|" not in q[1]["text"], q
    print("a table of options that nobody printed: left out")
    assert not settle(SIDE, [AFTER]).open and settle(SIDE, [AFTER.replace("(2) 5", "(2) 8")]).open
    print("lists side by side and one after the other: the same, unless a number differs")
    q = split_questions("11. The roots are\nA) not equal \u00a0\u00a0\u00a0 B) not real\nC ) rational \u00a0\u00a0\u00a0 D) equal\n\n12. The value is\nA) 1 \u00a0\u00a0 B) 2 \u00a0\u00a0 C ) 3 \u00a0\u00a0 (D) not defined")
    assert [list(x["options"].values()) for x in q] == [["not equal", "not real", "rational", "equal"], ["1", "2", "3", "not defined"]], q
    print("options in rows: right")
    test_reach()
    test_many()
