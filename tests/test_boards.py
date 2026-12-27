"""Question papers of other boards: how options and numbers are printed there. No model needed: python tests/test_boards.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from boltaparcha.split import split_questions

DIGITS = """41. Which of the following statements is correct ?
(a) Sound needs a medium.
(b) Light needs a medium.
(c) Both need a medium.
(1) (a) only
(2) (b) only
(3) (a) and (c)
(4) none of these
42. The value of $f(1)$ is given by equation (1). It is
(1) 2 (2) 4 (3) 6 (4) 8
43. Match List I with List II.
(a) newton (i) force
(b) joule (ii) energy
(c) watt (iii) power
(d) pascal (iv) pressure
(1) (a)-(i), (b)-(ii)
(2) (a)-(ii), (b)-(i)
(3) (a)-(iii), (b)-(iv)
(4) (a)-(iv), (b)-(iii)"""
FIVE = """12. Who wrote it ?
(A) Kalidasa
(B) Banabhatta
(C) Bhasa
(D) Two of the above
(E) None of the above
13. In a field (E) a charge moves. What acts on it ?
(A) a force
(B) nothing
(C) a field (E)
(D) a mass
(E) None of the above"""
OPEN = """1. State the first law of motion.
2. Define the following terms :
(i) mass (ii) weight
3. A body of mass 5 kg rests on a table. Find the force on it.
4. What is inertia ?"""
MIXED = """Q.46 The rank of the matrix is
(A) 1
(B) 2
(C) 3
(D) 4
Q.47 The value of the integral, rounded to two decimal places, is ____
Q.48 The capital of the State is
(A) one
(B) two
(C) three
(D) four"""

TABLE = """| No. | Question | Marks |
|---|---|---|
| 7. | The roots of $x^2-1=0$ are | 1 |
| | (a) equal | |
| | (b) 1 and -1 | |
| | (c) 0 and 1 | |
| | (d) not real | |
| 8. | A tank is filled in 3 hours. In one hour it is filled to | 1 |
| | (a) $\\frac{1}{2}$ | |
| | (b) $\\frac{1}{3}$ | |
| | (c) $\\frac{2}{3}$ | |
| | (d) $\\frac{1}{4}$ | |
| | **Section B** | |
| 9. | (A) Find the area of the field. | 2 |
| | OR | |
| | (B) Find the length of its fence. | |"""
CAPITALS = """14 Which of these is a gas at room temperature?
A. iron
B. oxygen
C. copper
D. sulphur
15 Look at the lens.
| | Colour of ray A | Colour of ray B |
|---|---|---|
| A. | blue | red |
| B. | green | yellow |
| C. | red | violet |
| D. | violet | blue |
16 Read the text and attempt the parts.
A. What is a cell?
B. Who saw it first?
C. How is it stained?
D. Why does it divide?"""
LIST = """21. Arrange the steps.
1. Heat the water.
2. Add the salt.
3. Stir it.
4. Let it cool.
22. Why does the salt dissolve faster in hot water?"""
TALK = """The page does not show two columns of questions. It is a single sheet with a table, and the numbered items are:

26. State the law of floating bodies.
27. Why does ice float?"""
TWO = """1. நீரின் கொதிநிலை என்ன?
What is the boiling point of water?
(a) 90 டிக்ரி / 90 degrees
(b) 100 டிக்ரி / 100 degrees
(c) அறிய முடியாது / not known
(d) எதுவுமில்லை / none"""


def check(name, text, numbers, options, labels=None):
    got = split_questions(text)
    assert [q["n"] for q in got] == numbers, (name, [q["n"] for q in got])
    assert ["".join(q["options"]) for q in got] == options, (name, ["".join(q["options"]) for q in got])
    assert all(q.get("labels") == labels for q in got), name
    return got


if __name__ == "__main__":
    g = check("options in digits", DIGITS, [41, 42, 43], ["abcd"] * 3, "12345")
    assert "(b) Light needs a medium." in g[0]["text"] and g[0]["options"]["c"] == "(a) and (c)" and "equation (1)" in g[1]["text"] and g[1]["options"]["d"] == "8"
    assert "(d) pascal (iv) pressure" in g[2]["text"] and g[2]["options"]["b"] == "(a)-(ii), (b)-(i)"
    g = check("five options", FIVE, [12, 13], ["abcde"] * 2)
    assert g[1]["options"]["c"] == "a field (E)" and g[1]["options"]["e"] == "None of the above"
    check("no options at all", OPEN, [1, 2, 3, 4], ["", "", "", ""])
    check("a question to be answered with a number", MIXED, [46, 47, 48], ["abcd", "", "abcd"])
    g = check("the whole paper is one table", TABLE, [7, 8, 9], ["abcd", "abcd", ""])
    assert g[0]["text"] == "The roots of $x^2-1=0$ are" and g[2]["before"] == "Section B" and "OR" in g[2]["text"] and "(B) Find" in g[2]["text"]
    g = check("options A. B. C. D., in a table, and four tasks that are no options", CAPITALS, [14, 15, 16], ["abcd", "abcd", ""])
    assert g[0]["options"]["b"] == "oxygen" and g[1]["options"]["a"] == "Colour of ray A: blue; Colour of ray B: red" and "D. Why does it divide?" in g[2]["text"]
    g = check("a list inside a question", LIST, [21, 22], ["", ""])
    assert "4. Let it cool." in g[0]["text"]
    g = check("the model talks before it reads", TALK, [26, 27], ["", ""])
    assert not g[0]["before"]
    assert not split_questions("The page does not show any questions. It is a cover with the title and the time allowed.")
    g = check("two languages, one below the other", TWO, [1], ["abcd"])
    assert g[0]["text"] == "What is the boiling point of water?" and g[0]["options"]["c"].endswith("not known"), g
    print("all board styles are split as they should be")
