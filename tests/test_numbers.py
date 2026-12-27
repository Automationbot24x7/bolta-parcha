"""Question numbers across pages: misread ones, lost ones, papers that count from 1 again in every part. No model needed: python tests/test_numbers.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from boltaparcha.exam import join_pages

ABCD = dict(a="1", b="2", c="3", d="4")


def page(k, numbers, also=(), follows=True, **more):
    also = dict(zip(range(len(numbers)), also))
    return {"page": k, "follows": follows, "questions": [{"n": n, "before": "", "text": f"text {k}.{i}", "options": dict(ABCD), "doubts": [], "sure": True, "also": [also[i]] if i in also else [], **more} for i, n in enumerate(numbers)]}


def got(*pages):
    return [q["n"] for q in join_pages(list(pages)) if not q.get("unreadable")]


def told(*pages):
    """Numbers that were not found: the student hears so, in their place."""
    return [q["n"] for q in join_pages(list(pages)) if q.get("unreadable") and not q["sure"]]


if __name__ == "__main__":
    good = {}
    one, two, three = page(3, range(1, 8)), page(5, range(8, 13)), page(9, range(20, 25))
    good["nothing to repair"] = got(one, two, page(7, range(13, 20)), three) == list(range(1, 25))
    good["18 for 13, the next page says so"] = got(one, two, page(7, [18, 19, 20, 21, 22, 23, 24]), three) == list(range(1, 25))
    good["18 for 13, the second reading says so"] = got(one, two, page(7, [18, 19, 20], [13, 14, 15])) == list(range(1, 16))
    good["29 for 20 on the last page"] = got(one, two, page(7, range(13, 20)), page(9, [29, 31, 32, 33, 34], [29, 31, 32])) == list(range(1, 25))
    lost, gap, far = (one, two, page(7, [14, 15, 16], [14, 15, 16])), (one, page(7, [18, 19, 20], follows=False)), (one, page(7, [38, 39, 40], follows=False))
    good["the page before lost a question, and the student is told"] = got(*lost) == [*range(1, 13), 14, 15, 16] and told(*lost) == [13]
    good["a page is missing in between, and the student is told"] = got(*gap) == [*range(1, 8), 18, 19, 20] and told(*gap) == list(range(8, 18))
    good["thirty numbers further on: another part of the paper"] = got(*far) == [*range(1, 8), 38, 39, 40] and told(*far) == []
    good["the second part starts at 101"] = got(one, page(4, [101, 102, 103], [101, 102, 103])) == [*range(1, 8), 101, 102, 103]
    good["a number that was not read"] = got(one, page(5, [None, 9, 10])) == list(range(1, 11))
    parts = join_pages([one, two, page(6, [1, 2, 3]), page(7, [4, 5])])
    good["every part counts from 1"] = [q["n"] for q in parts] == list(range(1, 18)) and parts[12]["printed"] == 1 and "printed" not in parts[0]
    for name, ok in good.items():
        print(f"{name}: {'right' if ok else 'WRONG'}")
    sys.exit(not all(good.values()))
