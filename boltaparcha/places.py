"""Where the questions of a page stand, so that single questions can be cut out and looked at again."""
from __future__ import annotations

import itertools, math, re
from dataclasses import dataclass

from .coverage import own


@dataclass(frozen=True)
class Place:
    box: tuple
    exact: bool                   # False: a stretch of the column in which the question must stand
    column: int = 0


def places_of(questions, answers, boxes, geometry):
    """The box of every question. The print gives them when as many marks were found in a column as questions were read there.
    Otherwise the length of the texts says which of the marks belongs to which question, and a question
    without a mark gets the stretch between its neighbours."""
    spots, numbered, out = geometry["spots"], [q for q in questions if q["n"] is not None], {}
    if len(spots) == len(numbered):
        return {q["n"]: Place(tuple(s[1:]), True, s[0]) for q, s in zip(numbered, spots)}
    columns = [tuple(b) for b in geometry["columns"]] or [(0, 0, *geometry["size"])]
    where = {}
    for q in numbered:                                            # in which column was it read?
        for c, a in enumerate(answers):
            if len(boxes) == len(columns) and re.search(rf"(?m)^\W{{0,4}}{q['n']}\s*[.):]", a["text"]):
                where.setdefault(q["n"], c)
    for c, (x0, y0, x1, y1) in enumerate(columns):
        mine = [q for q in numbered if where.get(q["n"]) == c]
        tops, end = [s[2] for s in spots if s[0] == c], max([s[4] for s in spots if s[0] == c], default=0)
        if not mine:
            continue
        first, last = geometry.get("extents", {c: (y0, y1)})[c]
        last, size = max(last, end), [_lines(q) for q in mine]
        guess = [first + (last - first) * (sum(size[:i]) + _lines({**q, "text": "", "options": {}}) - 1.2) / sum(size) for i, q in enumerate(mine)]
        match = _match(guess, tops)                               # index of the mark for every question, or None
        for i, q in enumerate(mine):
            after = next((tops[match[k]] for k in range(i + 1, len(mine)) if match[k] is not None), last + 6)
            if match[i] is not None and (i + 1 == len(mine) or match[i + 1] is not None):
                out[q["n"]] = Place((x0, tops[match[i]], x1, after), True, c)
            else:
                begin = next((tops[match[k]] for k in range(i, -1, -1) if match[k] is not None), max(y0, first - 8))
                out[q["n"]] = Place((x0, begin, x1, after), False, c)
    return out


def marks_of(places):
    """{question number: (column, top)} for the questions whose number was found in the print."""
    return {n: (p.column, p.box[1]) for n, p in places.items() if p.exact}


def above(n, questions, places, geometry, unit):
    """The box of the directions, the passage or the data printed above question n, or None when its place is not known.
    In the middle of a column it begins where the words of the question before end."""
    p = places.get(n)
    if not p or not p.exact or "lines" not in geometry:
        return None
    lines = geometry["lines"][p.column]
    earlier = [m for m, q in places.items() if q.column == p.column and q.exact and q.box[1] < p.box[1]]
    start = max((places[m].box[1] for m in earlier), default=-1)
    inside = [l for l in lines if start - 3 <= (l[0] + l[1]) / 2 < p.box[1] - 3]
    if earlier and unit:
        between = [q for q in questions if q["n"] is not None and places.get(q["n"]) and start <= places[q["n"]].box[1] < p.box[1] and places[q["n"]].column == p.column]
        need, k = unit * sum(own(q) for q in between), 0
        while k < len(inside) and need > 0.35 * inside[k][2]:
            need -= inside[k][2]; k += 1
        inside = inside[max(0, k - 1):]                           # one line more, to be safe
    if not inside:
        return None
    x0, _, x1, _ = geometry["columns"][p.column]
    return (x0, max(0, inside[0][0] - 8), x1, max(inside[-1][1] + 6, p.box[1] - 2))


def runs_on(n, questions, places, geometry):
    """The box at the top of the next column when question n goes on there, or None."""
    p = places.get(n)
    if not p or not p.exact or "lines" not in geometry or p.column + 1 >= len(geometry["columns"]):
        return None
    if any(q.column == p.column and q.box[1] > p.box[1] for q in places.values()):
        return None                                               # it is not the last one in its column
    c = p.column + 1
    first = min(((q.box[1], m) for m, q in places.items() if q.column == c and q.exact), default=None)
    if not first or next((q["before"] for q in questions if q["n"] == first[1]), ""):
        return None                                               # what stands there belongs to the next question
    inside = [l for l in geometry["lines"][c] if (l[0] + l[1]) / 2 < first[0] - 3]
    x0, _, x1, _ = geometry["columns"][c]
    return (x0, max(0, inside[0][0] - 8), x1, max(inside[-1][1] + 6, first[0] - 2)) if inside else None


def in_words(place, geometry):
    """Where a sighted helper should look: 'left column, lower half'."""
    (W, H), cols = geometry["size"], geometry["columns"]
    middle = (place.box[1] + place.box[3]) / 2 / H
    side = "" if len(cols) == 1 or place.box[2] - place.box[0] > 0.7 * W else "left column, " if place.box[2] <= W * 0.7 else "right column, "
    return side + ("upper half" if middle < 0.42 else "lower half" if middle > 0.58 else "middle")


def on_twin(numbers, columns, geometry):
    """Where the questions stand on the Hindi page: the print gives as many marks as numbers were read there, or the
    question gets the stretch around its share of the column. numbers: [[31, 32], [33, 34]] by column."""
    columns = columns or [(0, 0, *geometry["size"])]
    out = {}
    for c, (nums, (x0, y0, x1, y1)) in enumerate(zip(numbers, columns)):
        mine = [s for s in geometry["spots"] if s[0] == c]
        if len(mine) == len(nums):
            out.update({n: tuple(s[1:]) for n, s in zip(nums, mine)})
        else:
            first, last = geometry["extents"][c]
            step = (last - first) / max(1, len(nums))
            out.update({n: (x0, max(y0, round(first + step * (i - 0.6))), x1, min(y1, round(first + step * (i + 1.6)))) for i, n in enumerate(nums)})
    return out


def _match(guess, tops):
    """Give marks to questions in order so that they stand as near as possible to where the texts put them."""
    n, m = len(guess), len(tops)
    if n <= m:
        best = min(itertools.combinations(range(m), n), key=lambda c: sum(abs(g - tops[k]) for g, k in zip(guess, c)))
        return list(best)
    best = min(itertools.combinations(range(n), m), key=lambda c: sum(abs(guess[i] - t) for i, t in zip(c, tops)))
    return [best.index(i) if i in best else None for i in range(n)]


def _lines(q):
    """About how many printed lines a question takes, for a guess at where it stands."""
    n = 1.2
    for t in [q["before"], q["text"], *q["options"].values()]:
        for line in (t or "").split("\n"):
            n += math.ceil(len(re.sub(r"\\[a-zA-Z]+|[${}|]", "", line)) / 44) * (1.8 if "\\frac" in line or "matrix" in line else 1) if line.strip() else 0
        n += 7 if "[figure]" in (t or "") else 0
    return n
