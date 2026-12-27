"""One formula can be written in many ways that look the same on paper. The judge must not care which one a system uses."""
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from boltaparcha.compare import judge, tokens
from boltaparcha.maths import say

PRINTED = r"Let $\varphi(x) = \begin{cases} 1 & \text{if } \sum_{i=1}^{4} x_i > 2 \\ 0.1 & \text{if } \sum_{i=1}^{4} x_i = 2 \\ 0 & \text{if } \sum_{i=1}^{4} x_i < 2 \end{cases}$ be a test"
SAME = {"another command for the sum sign": PRINTED.replace(r"\sum", r"\Sigma"), "the sign itself": PRINTED.replace(r"\sum", "Σ"), "another command for words": PRINTED.replace(r"\text", r"\mbox"),
        "an array behind a brace": PRINTED.replace(r"\begin{cases}", r"\left\{\begin{array}{ll}").replace(r"\end{cases}", r"\end{array}\right."), "words without a command": PRINTED.replace(r"\text{if }", "if ")}
WRONG = {"a sign turned": PRINTED.replace("> 2", "< 2"), "a number changed": PRINTED.replace("0.1", "0.7"), "an index lost": PRINTED.replace("i=1", "i=4", 1)}


def test_same():
    for name, t in SAME.items():
        assert judge(PRINTED, tokens(t), [37])["level"] == "right", name


def test_wrong():
    for name, t in WRONG.items():
        assert judge(PRINTED, tokens(t), [37])["level"] == "wrong", name


def test_heard():
    assert say(r"\Sigma_{i=1}^{4} x_i") == say(r"\sum_{i=1}^{4} x_i")
    assert "sigma" in say(r"\Sigma_{12}")                      # a matrix with that name


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f(); print("ok", name)
