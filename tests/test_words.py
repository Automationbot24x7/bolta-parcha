"""Formulas in words: what a listener hears. python tests/test_words.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from boltaparcha import maths

HEARD = {
    r"5^5 \times 2^8": "5 to the power 5 times 2 to the power 8",
    r"-\frac{25}{7}": "minus 25 over 7",
    r"\frac{x^2+y^2}{x^2-y^2}": "fraction, x squared plus y squared, over, x squared minus y squared, end fraction",
    r"\int_0^{\frac{\pi}{2}} \sin^2 x\,dx": "integral from 0 to pi over 2, of sine squared x d x",
    r"\log_{10} 2 = 0.3010": "log to the base 10 of 2 equals 0.3010",
    r"\begin{bmatrix} 2 & 1 \\ 5 & 3 \end{bmatrix}": "matrix, 2 by 2, row 1: 2, 1; row 2: 5, 3; end matrix",
    r"x \to 0": "x tends to 0",
    # chemistry is read as a teacher reads it: no "sub", and the arrow gives
    r"C_3H_8 + xO_2 \rightarrow 3CO_2 + 4H_2O": "C 3 H 8 plus x O 2 gives 3 C O 2 plus 4 H 2 O",
    r"N_2 + 3H_2 \rightleftharpoons 2NH_3": "N 2 plus 3 H 2 in equilibrium with 2 N H 3",
    r"HSO_4^-": "H S O 4 minus",
}

if __name__ == "__main__":
    wrong = [(f, maths.say(f), w) for f, w in HEARD.items() if maths.say(f) != w]
    for f, got, want in wrong:
        print(f"{f}\n   says  {got}\n   should say  {want}")
    print(f"formulas in words: {len(HEARD) - len(wrong)} of {len(HEARD)} right")
    sys.exit(bool(wrong))
