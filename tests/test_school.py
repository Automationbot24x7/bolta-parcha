"""School papers: instructions on the first page, questions to be answered in words, and the version that some boards
print for visually impaired students beside a question with a drawing. All texts are made up. No model needed.

  python tests/test_school.py
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from boltaparcha.player import build
from boltaparcha.split import after_instructions, split_questions

RULES = """MODEL PAPER
SCIENCE
Maximum Marks: 40    Time Allowed: 2 hours
General Instructions:
1. This question paper has two sections. All questions are compulsory.
2. Section A has multiple choice questions of 1 mark each.
3. Section B has questions to be answered in words.
"""
FIRST = """Section A
1. Which gas do green plants take in to make food?
(a) Oxygen
(b) Carbon dioxide
(c) Nitrogen
(d) Hydrogen
2. The lamp in the drawing does not glow. The liquid in the beaker is most likely
[figure]
(a) salt water
(b) dilute hydrochloric acid
(c) distilled water
(d) lemon juice
For Visually Impaired Students
Which one of these does not conduct electricity?
(a) Salt water
(b) Dilute hydrochloric acid
(c) Distilled water
(d) Lemon juice
"""
WORDS = """3. State Ohm's law. Name the unit of resistance. [2]
4. (i) What is meant by a balanced chemical equation?
(ii) Balance: $H_2 + O_2 \\rightarrow H_2O$ [3]
OR
Explain why iron rusts faster near the sea.
"""
COVER = """GENERAL ABILITY TEST
Time Allowed: Two Hours
INSTRUCTIONS
1. Check that this test booklet has no missing pages.
2. Write the booklet series on the answer sheet.
3. Mark all responses only on the separate answer sheet.
4. Give the answer sheet to the invigilator."""


def main():
    good = {}
    k = after_instructions(RULES + FIRST)
    good["instructions, then questions"] = (RULES + FIRST)[k:].lstrip().startswith("1. Which gas")
    good["only instructions"] = after_instructions(COVER) == len(COVER)
    good["a class test without instructions"] = after_instructions(FIRST) == 0 and after_instructions(WORDS) == 0
    good["instructions, then questions in words"] = (RULES + WORDS.replace("3. State", "1. State").replace("4. (i)", "2. (i)"))[after_instructions(RULES + WORDS.replace("3. State", "1. State").replace("4. (i)", "2. (i)")):].startswith("1. State")
    q = split_questions(FIRST)
    good["the version for visually impaired students"] = [x["n"] for x in q] == [1, 2] and q[1]["text"].startswith("Which one of these") and q[1]["options"]["c"] == "Distilled water" and "version" in q[1] and "version" not in q[0]
    qs = [{**x, "sure": True, "doubts": [], "page": 1, "shared": None} for x in q + split_questions(WORDS)]
    page = build({"title": "Test", "kicker": "", "minutes": 60, "minus": "0", "footer": "", "questions": qs})
    good["a box for answers in words"] = page.count("<textarea id=\"w") == 2 and 'for="w3"' in page and page.count("<fieldset>") == 2 and "version for visually impaired candidates" in page
    for name, ok in good.items():
        print(f"{name}: {'right' if ok else 'WRONG'}")
    return all(good.values())


if __name__ == "__main__":
    sys.exit(not main())
