"""When a look at the page did not bring everything back.

Two things happen to every reading model now and then. It gets stuck and writes the same words until its room is used up;
then the rest of the column is lost. Or it steps over a whole question; then the numbers jump and nobody hears it.
Both can be seen without knowing the page: from the way the answer ends, and from the numbers and the ink in the print.
"""
from __future__ import annotations

import difflib, re

from .coverage import own, unit_of, unread
from .places import marks_of
from .split import split_questions

MOST = 8                         # so many questions in a row can be missing, more is another kind of paper


def unlooped(text):
    """A text that ends in an endless repetition, with the repeated piece kept once."""
    for size in range(1, 401):
        run = 0
        while run + size < len(text) and text[-1 - run] == text[-1 - run - size]:
            run += 1
        if run >= max(4 * size, 60):
            return text[: len(text) - run]
    return text


def ended(answer):
    return answer.get("stop") != "length"


def middle(box, column, geometry):
    """Where to cut a part of a column in two: above a question number near its middle, or between two lines there."""
    x0, y0, x1, y1 = box
    lines = sorted(l for l in geometry["lines"][column] if l[0] >= y0 - 3 and l[1] <= y1 + 3) if "lines" in geometry else []
    if len(lines) < 4:
        return None
    first, last = lines[0][0], max(l[1] for l in lines)
    near = lambda y: first + 0.25 * (last - first) < y < first + 0.75 * (last - first)
    tops = [s[2] - 6 for s in geometry["spots"] if s[0] == column and near(s[2])]
    gaps, low = [], lines[0][1]
    for l in lines[1:]:
        if l[0] > low + 1:
            gaps.append((low + l[0]) // 2)
        low = max(low, l[1])
    return min(tops or [g for g in gaps if near(g)], key=lambda y: abs(y - (first + last) / 2), default=None)


def joined(parts):
    """The answers to the parts of a column as one answer."""
    text, low = "", []
    for a in parts:
        t = a["text"] if ended(a) else unlooped(a["text"])
        low += [[at + len(text), token, p] for at, token, p in a.get("low") or [] if at < len(t)]
        text += t.rstrip("\n") + "\n"
    return {"text": text, "low": low, "stop": "stop" if all(map(ended, parts)) else "length"}


def left_out(questions, places, geometry):
    """Where whole questions stand that nobody read: [{"areas": [(column, box)], "after": number, "numbers": the missing ones}].
    There has to be a sign in the print, too: more question numbers than questions, or ink without words."""
    if "lines" not in geometry:
        return []
    read = [q["n"] for q in questions if q["n"] in places]
    if not read or read != sorted(set(read)):
        return []
    columns, marks = geometry["columns"] or [[0, 0, *geometry["size"]]], {}
    for s in geometry["spots"]:
        marks.setdefault(s[0], []).append(s[2])
    mine = {c: [n for n in read if places[n].column == c] for c in range(len(columns))}
    dry = {s["column"] for g in unread(questions, marks_of(places), geometry) if g["lines"] >= 1.2 for s in g["stretches"] if s["lines"]}
    spare = {c for c in mine if len(marks.get(c, [])) > len(mine[c])}
    unit, words = unit_of(questions, marks_of(places), geometry), {q["n"]: own(q) for q in questions}

    def area(c, a, b):
        """The part of column c from where the words of question a end (or from its top) down to question b (or to its end)."""
        x0, y0, x1, y1 = columns[c]; tops = sorted(marks.get(c, [])); n = mine[c]
        first, last = geometry["extents"][c]; y0, y1 = max(y0, first - 10), min(y1, last + 10)
        top = tops[n.index(a)] - 6 if a in n and n.index(a) < len(tops) else y0
        if a in n and unit:
            need, here = unit * words[a], [l for l in geometry["lines"][c] if (l[0] + l[1]) / 2 > top]
            following = next((t for t in tops if t > top + 12), y1)
            for l in here:
                if need <= 0.35 * l[2] or l[0] > following - 3:   # never past the next number in the print
                    break
                need, top = need - l[2], l[0] - 6                 # the last line of question a comes along, to be safe
        from_end = len(n) - n.index(b) if b in n else 0
        bottom = tops[-from_end] - 4 if from_end and from_end <= len(tops) else y1
        return (c, (x0, max(y0, top), x1, bottom)) if bottom - top > 40 else None

    out = []
    pairs = [(None, read[0])] * (read[0] > 1) + [(a, b) for a, b in zip(read, read[1:]) if 1 < b - a <= MOST + 1] + [(read[-1], None)]
    for a, b in pairs:
        ca, cb = places[a].column if a else 0, places[b].column if b else len(columns) - 1
        between = range(ca, cb + 1)
        if a and b:
            signs = [c for c in between if c in spare or c in dry]
            numbers = list(range(a + 1, b))
        else:                                                     # before the first or after the last question of the page the numbers cannot tell
            signs = [c for c in between if c in spare and c in dry]
            numbers = list(range(max(1, b - MOST), b)) if b else list(range(a + 1, a + MOST + 1))
        areas = [x for x in (area(c, a if c == ca else None, b if c == cb else None) for c in signs) if x]
        if areas:
            out.append({"areas": areas, "after": a, "numbers": numbers})
    return out


def taken_up(questions, hole, answers):
    """Put the questions that were found at last into their place. Returns [(number, column)] of the new ones."""
    known, new = {q["n"] for q in questions}, []
    for (column, _), a in zip(hole["areas"], answers):
        for q in split_questions(a["text"] if ended(a) else unlooped(a["text"]), written=any(q.get("written") for q in questions)):
            if q["n"] in hole["numbers"] and q["n"] not in known and not q.get("counted") and (q["options"] or q["text"]):
                known.add(q["n"]); new.append((q, column))
    if hole["after"] is None or hole["numbers"][-1] - hole["numbers"][0] + 1 == MOST:       # at the ends of a page: only what goes on without a jump
        run, keep = hole["after"], []
        for q, c in (new if run is not None else new[::-1]):
            if run is None and q["n"] + 1 in known or run is not None and q["n"] == run + 1:
                keep.append((q, c)); run = q["n"] if run is not None else None
        new = keep if run is not None else keep[::-1]
    if not new:
        return []
    at = next((i + 1 for i, q in enumerate(questions) if q["n"] == hole["after"]), None) if hole["after"] is not None else next(i for i, q in enumerate(questions) if q["n"] is not None)
    # the first look may have kept pieces of them, in the question before, in the one after, or as text without a number
    last = questions[at - 1] if at else None
    if last and last["n"] is not None:
        for q, _ in new:
            start = re.compile(rf"\n\W{{0,4}}{q['n']}\s*[.):]")
            last["text"] = start.split(last["text"])[0]; last["options"] = {o: start.split(v)[0].strip() for o, v in last["options"].items()}
    for i in (at, at - 1):
        near = questions[i] if 0 <= i < len(questions) else None
        if near and near["before"] and any(alike(q["before"], near["before"]) or holds(near["before"], q["text"]) for q, _ in new):
            near["before"] = ""                                   # the directions stand above the question that was left out
        if near and near["n"] is None and (not near["before"] and not near["text"] and not near["options"] or any(alike(q["text"], near["text"]) for q, _ in new)):
            del questions[i]; at -= i < at
    questions[at:at] = [q for q, _ in new]
    return [(q["n"], c) for q, c in new]


def _plain(text):
    return re.sub(r"\W+", " ", text).strip().lower()


def alike(a, b):
    a, b = _plain(a), _plain(b)
    return bool(a and b) and difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() > 0.8


def holds(long, short):
    return len(_plain(short)) > 15 and _plain(short)[:60] in _plain(long)


def only_there(questions, second, places, geometry=None):
    """Questions that the plain reading of the page has and the first look has not. They are put into their place when the
    numbers around them say that they belong there, one after the other: a whole column may be missing. Returns [(number, column)] like taken_up."""
    out, more = [], True
    without = sum(not any(s["options"].values()) for s in second.values()) > 0.6 * len(second)      # "Statement (I) ... Statement (II) ...": the options stand once, above all of them
    while more:
        more = False
        for n in sorted(set(second) - {q["n"] for q in questions}):
            known = [q["n"] for q in questions if q["n"] is not None]
            if known != sorted(set(known)) or not (n - 1 in known or n + 1 in known) or not (second[n]["options"] or without):
                continue
            i = next((i for i, q in enumerate(questions) if q["n"] is not None and q["n"] > n), len(questions))
            near = places.get(n - 1) or places.get(n + 1)
            questions.insert(i, dict(second[n])); out.append((n, near.column if near else 0)); more = True
    numbers = [q["n"] for q in questions if q["n"] is not None]
    spots = sorted((s[0], s[2]) for s in (geometry or {}).get("spots", []))
    if len(spots) == len(numbers):                                # as many numbers in the print as questions: the print says in which column each one stands
        out = [(n, spots[numbers.index(n)][0]) for n, _ in out]
    return out
