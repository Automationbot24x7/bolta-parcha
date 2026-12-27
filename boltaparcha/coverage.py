"""Was something printed here that nobody read?

A model that reads a page sometimes leaves a line, a set of options or a whole passage out, and nothing in its answer
says so. For a listener that is the worst mistake, because a gap cannot be heard. So the print is measured without a
model: how much of each line is covered with ink. The words that were read need a certain width, too. On one page both
amounts stand in a fixed ratio, and a question with clearly more print than words has a gap.
"""
from __future__ import annotations

import re
import statistics

from .bare import tidy_markup

# widths of the letters of an ordinary book face, in thousandths of the type size
_WIDE = dict(zip("abcdefghijklmnopqrstuvwxyz", [444, 500, 444, 500, 444, 333, 500, 500, 278, 278, 500, 278, 778, 500, 500, 500, 500, 333, 389, 278, 500, 500, 722, 500, 500, 444]))
_WIDE |= dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", [722, 667, 667, 722, 611, 556, 722, 722, 333, 389, 722, 611, 889, 722, 722, 556, 722, 667, 556, 611, 722, 722, 944, 722, 722, 611]))
_WIDE |= {c: 500 for c in "0123456789"} | {c: 270 for c in ".,;:'!|"} | {c: 333 for c in "()-[]"}
_LAYOUT = re.compile(r"\\(?:d?frac|sqrt|left|right|big[lr]?|Big[lr]?|begin\s*\{\w+\}|end\s*\{\w+\}|text|mathrm|textrm|mathbf|displaystyle|q?quad|hspace\s*\{[^}]*\}|[,;:! ])")

MORE = 0.085          # so much more print than words, as a share of the words, is a gap
LEAST = 0.35         # a digit covers half a line height or more; words that would have less than this were never printed
LINE = 0.62          # and at least so much of a full line


def width(text: str) -> float:
    """How wide the visible characters of a text are, in digits (a digit is 1)."""
    t = _LAYOUT.sub("", tidy_markup(text or "")).replace("[figure]", "").replace("[unclear]", "")
    t = re.sub(r"\\[a-zA-Z]+", "n", t)
    return sum(_WIDE.get(c, 520) for c in re.sub(r"[${}\\^_&|\s]", "", t)) / 500


def own(q):
    """The words of a question below its number."""
    labels = "".join(f"({o})" for o in q["options"])
    return width(" ".join([f"{q['n']}." if q.get("n") is not None else "", q["text"], labels, *q["options"].values(), q.get("after") or ""]))


def stretches(questions, marks, geometry):
    """The page cut at the marks that belong to a question: [{"numbers", "head", "column", "top", "bottom", "print", "words", "figure"}].
    marks: {question number: (column, top)}. The first stretch of a column is what stands above its first mark."""
    order = [q for q in questions if q["n"] is not None]
    begin = [q for q in questions[:1] if q["n"] is None]                   # the end of a question from the page before
    out, last = [], None
    for c, lines in enumerate(geometry["lines"]):
        mine = sorted(((top, n) for n, (col, top) in marks.items() if col == c))
        cuts = [(-1, None)] + mine + [(10 ** 9, None)]
        for (top, n), (end, _) in zip(cuts, cuts[1:]):
            inside = [l for l in lines if top - 3 <= (l[0] + l[1]) / 2 < end - 3]
            out.append({"numbers": [n] if n is not None else [], "head": n is None, "column": c, "lines": inside, "print": sum(l[2] for l in inside),
                        "top": inside[0][0] if inside else max(top, 0), "bottom": inside[-1][1] if inside else max(top, 0), "words": 0.0, "figure": False})
    # give every question to the stretch in which it begins, and shared text to the stretch in which it is printed
    at = 0
    for q in begin:
        out[0]["words"] += own(q); out[0]["figure"] |= "[figure]" in q["text"]
    place = {n: i for i, s in enumerate(out) for n in s["numbers"]}
    for q in order:
        i = place.get(q["n"], at)
        if q["n"] not in place:
            out[i]["numbers"].append(q["n"])
        before = i - 1 if q["n"] in place and i else i                    # it stands above the number: in the stretch before
        out[before]["words"] += width(q["before"]); out[i]["words"] += own(q)
        out[i]["figure"] |= "[figure]" in q["text"] + " ".join(q["options"].values()); out[before]["figure"] |= "[figure]" in q["before"]
        at = i
    if questions and questions[-1]["n"] is None and questions[-1] not in begin:       # shared text for the next page
        out[-1]["words"] += width(questions[-1]["before"]) + own(questions[-1])
    return out


def full_line(geometry, columns=None):
    """How much ink a line of text covers that runs across the whole column (of one of these columns, or of one just as wide)."""
    wide = [b[2] - b[0] for b in geometry["columns"]]
    best = 0
    for c, lines in enumerate(geometry["lines"]):
        if columns is not None and not any(abs(wide[c] - wide[o]) < 0.25 * wide[o] for o in columns):
            continue
        strips = {}
        for l in lines:
            strips.setdefault(l[3], []).append(l[2])
        best = max(best, sum(sorted(v)[int(0.8 * len(v))] for v in strips.values()))
    return best


def total(group, what):
    return sum(s[what] for s in group)


def _groups(questions, marks, geometry):
    """The last stretch of the left column and the head of the right column are weighed together, since a question may run on."""
    out = []
    for s in stretches(questions, marks, geometry) if "lines" in geometry else []:
        if s["head"] and s["column"] and out:
            out[-1] = out[-1] + [s]
        else:
            out.append([s])
    return [g for g in out if total(g, "print") or total(g, "words")]


def _unit(groups):
    """How much ink covers the width of one digit on this page: the middle one of its questions."""
    ratios = [total(g, "print") / total(g, "words") for g in groups if total(g, "words") > 40 and total(g, "print") and not any(s["figure"] for s in g)]
    return statistics.median_low(ratios) if len(ratios) > 1 or ratios and len(groups) > 1 else None


def unit_of(questions, marks, geometry):
    return _unit(_groups(questions, marks, geometry))


def crowded(questions, marks, geometry):
    """The numbers of questions with far more words than the print at their place can hold: made up, or said again and again."""
    heights = [l[1] - l[0] for lines in geometry.get("lines", []) for l in lines]
    if not heights:
        return []
    least, joined = LEAST * statistics.median(heights), _groups(questions, marks, geometry)
    full = lambda g: total(g, "words") > 40 and total(g, "print") < least * total(g, "words")
    return [n for i, g in enumerate(joined) if full(g) and all(full(g + h) for h in joined[max(0, i - 1): i] + joined[i + 1: i + 2])      # or is only the mark wrong?
            for s in g for n in s["numbers"]]


def unread(questions, marks, geometry):
    """Stretches of the page with more print than words: [{"numbers": questions in it, "stretches": [...], "lines": how much is missing}]."""
    joined = _groups(questions, marks, geometry)
    unit = _unit(joined)
    if not unit:
        return []

    def full(g):
        return full_line(geometry, {s["column"] for s in g if s["lines"]} or None)

    def gap(g):
        rest = total(g, "print") - unit * total(g, "words")
        return rest if rest > max(MORE * unit * total(g, "words"), LINE * full(g)) else 0
    out = []
    for i, g in enumerate(joined):
        if any(s["figure"] for s in g) or not gap(g):
            continue
        around = [h for h in joined[max(0, i - 1): i] + joined[i + 1: i + 2] if total(h, "print") < unit * total(h, "words")]
        if any(not gap(g + h) for h in around):
            continue                                                        # the neighbour has as much too little: only the mark is wrong
        out.append({"numbers": [n for s in g for n in s["numbers"]], "stretches": g, "lines": round(gap(g) / full(g), 1)})
    return out
