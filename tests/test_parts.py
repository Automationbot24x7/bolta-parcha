"""Questions answered in writing, compared part by part. All texts are invented."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from boltaparcha.parts import marks_home, pieces, settle_parts, with_marks_of
from boltaparcha.split import after_instructions, split_questions

RIGHT = "(a) Explain how a kite stays in the air. 8\n(b) Describe the parts of a windmill. 6\n(c) What is a sluice ? 6"


def test_pieces():
    assert pieces(RIGHT)["b"] == "Describe the parts of a windmill. 6"
    assert pieces("No parts here.") is None
    inner = pieces("(b) Name two birds. 4\n(c) A pond holds 40 litres.\n(a) How deep is it ?\n(b) How wide is it ?")
    assert list(inner) == ["", "b", "c"] and "(a) How deep" in inner["c"]      # letters that begin again belong to the part they stand in


def test_marks_go_home():
    q = {"text": "Answer both :\n(a) 10+10 Explain how a kite stays in the air.\n(b) 8 Describe :\n6 (i) a windmill\n(ii) a sluice\n(c) What is a weir ? 6"}
    marks_home([q])
    assert q["text"] == "Answer both :\n10+10\n(a) Explain how a kite stays in the air.\n8\n(b) Describe :\n(i) a windmill\n(ii) a sluice\n6\n(c) What is a weir ? 6"
    q = {"text": "(a) Work out the volume :\n| 15 Height | Area |\n| 1 | 20 |\n(b) What is a contour ? 5"}
    marks_home([q])
    assert "| Height |" in q["text"] and q["text"].split("\n(b)")[0].endswith("\n15")
    for text in ("(a) Explain how a kite stays in the air.\n(b) 12 Pandas live here. Where ?", "(a) Find the current. 5\n(b) 10 Kg of ice melts. How long does it take ? 5"):
        q = {"text": text}
        marks_home([q])
        assert q["text"] == text                                  # a paper without marks, and a number that is a quantity


def test_vote_part_by_part():
    no_first = "(b) Describe the parts of a windmill. 6\n(c) What is a sluice ? 6"
    r = settle_parts(RIGHT, [RIGHT, no_first, no_first], True, [False, True, True])
    assert r.text == RIGHT and not r.open                         # an enlarged picture that begins too low takes nothing away
    r = settle_parts(no_first, [RIGHT, RIGHT], True, [False, True])
    assert pieces(r.text.replace("\n8", " 8").replace("\n6", " 6")) == pieces(RIGHT)                        # and what the first reading left out comes back
    r = settle_parts(RIGHT, ["Explain how a kite stays in the air. 8\n(a) Describe the parts of a windmill. 6\n(b) What is a sluice ? 6"])
    assert not r.open                                             # the letters are one too low, the words tell
    r = settle_parts(RIGHT, [RIGHT.replace("6\n(c)", "9\n(c)")])
    assert r.open == [["6 marks", "9 marks"]]
    r = settle_parts(RIGHT, [RIGHT.replace("windmill", "watermill")])
    assert len(r.open) == 1


def test_marks_from_the_plain_reading():
    bare = RIGHT.replace(" 8", "").replace(" 6", "")
    assert pieces(with_marks_of(bare, RIGHT))["a"].endswith("\n8") and with_marks_of(RIGHT, bare) == RIGHT


def test_number_before_every_part():
    text = "1. There are four questions.\n2. All carry equal marks.\n3. Answer in English only. Time allowed : 1 hour\n1. Answer both parts :\n1.(a) Explain how a kite stays in the air. 5\n1.(b) What is a sluice ? 5\n2.(a) Describe the parts of a windmill. 5\n2.(b) What is a weir ? 5"
    q = split_questions(text[after_instructions(text):])
    assert [x["n"] for x in q] == [1, 2] and list(pieces(q[0]["text"])) == ["", "a", "b"] and all(x["written"] for x in q)


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f(); print("ok", name)
