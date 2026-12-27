"""Where does each question stand on the page? Found from the print itself, without a model.

A question number hangs in the margin: one to three digits of equal height, a full stop, white space, and
everything that belongs to the question stands further right. That gives a box for every question, used for
close-up second readings, for the picture of a drawing, and for showing a helper the exact spot when
something could not be confirmed.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image

from .pages import column_boxes, long_strokes, once

WIDTH = 1000         # working width of one column in pixels
MEASURE = 9          # goes up whenever pages are measured differently, so that remembered measurements are renewed


@dataclass
class Spot:
    column: int
    box: tuple       # left, top, right, bottom in pixels of the page picture
    top: float       # height of the number on the page, 0 to 1


def _ink(img: Image.Image) -> np.ndarray:
    a = np.asarray(img.convert("L"), dtype=np.float32)
    small = img.convert("L").resize((max(1, img.width // 32), max(1, img.height // 32)), Image.BILINEAR)
    paper = np.asarray(small.resize(img.size, Image.BILINEAR), dtype=np.float32)
    return a < np.maximum(paper, np.percentile(a, 60)) * 0.66


def _runs(mask):
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()))


STRIPS = 7           # lines of print in a photo are never quite level: they are looked for in narrow strips


def _lines(ink, least=2):
    """Text lines as (top, bottom) rows."""
    rows = ink.sum(1) > least
    out = []
    for a, b in _runs(rows):
        if out and (a - out[-1][1] <= 2) and (b - a < 7 or out[-1][1] - out[-1][0] < 7):
            out[-1] = (out[-1][0], b)                   # dots of i, bars of fractions
        else:
            out.append((a, b))
    return [(a, b) for a, b in out if b - a >= 9]


def _mark(ink, a, b):
    """The short mark that opens a line, if white space follows it: (left, right, where the text goes on, what it looks like)."""
    w = ink.shape[1]
    runs = _runs(ink[a:b].any(0))
    while runs:                                         # skip dirt and remains of the line between the columns
        x0, x1 = runs[0]
        bit = ink[a:b, x0:x1]
        if bit.sum() >= 16 and not (x1 - x0 <= 4 and bit.any(1).mean() > 0.85):
            break
        runs = runs[1:]
    if len(runs) < 2:
        return None
    left, right, k = runs[0][0], runs[0][1], 1
    while k < len(runs) and runs[k][0] - right < 0.011 * WIDTH:
        right = runs[k][1]; k += 1
        if right - left > 0.12 * WIDTH:
            return None
    if k == len(runs):
        return None
    parts = []
    for x0, x1 in runs[:k]:
        ys = np.flatnonzero(ink[a:b, x0:x1].any(1))
        parts.append((x0, x1, int(ys[0]), int(ys[-1]) + 1))
    tall = max(p[3] - p[2] for p in parts)
    big = [p for p in parts if p[3] - p[2] > 0.45 * tall]
    dot = parts[-1][3] - parts[-1][2] <= 0.45 * tall and parts[-1][2] > parts[0][2] + 0.4 * tall and parts[-1][1] - parts[-1][0] <= 0.6 * tall
    level = max(p[3] - p[2] for p in big) - min(p[3] - p[2] for p in big) <= 0.2 * tall and max(p[2] for p in big) - min(p[2] for p in big) <= 0.18 * tall
    bracket = len(big) == 3 and right - left <= 0.08 * WIDTH and min(big[0][3] - big[0][2], big[-1][3] - big[-1][2]) >= 1.12 * max(p[3] - p[2] for p in big[1:-1])
    look = "bracket" if bracket else "number" if dot and level and len(big) <= 3 and right - left <= 0.105 * WIDTH else "other"
    return left, right, runs[k][0], look


@once
def _column_ink(img, box):
    """The ink of one column or band at working size, without its borders and without the line between the columns; and the scale."""
    col = img.crop(box)
    k = (WIDTH if col.width < 0.7 * img.width else 2 * WIDTH) / col.width
    ink = _ink(col.resize((round(col.width * k), round(col.height * k)), Image.BILINEAR))
    h, w = ink.shape
    page = img.height * k
    if box[1] == 0:
        ink[: int(page * 0.025)] = False
    if box[3] >= img.height:
        ink[int(h - page * 0.015):] = False
    if box[0] == 0:
        _clear_edge(ink)
    if box[2] >= img.width:
        _clear_edge(ink[:, ::-1])
    e = int(w * 0.012); ink[:, :e] = False; ink[:, w - e:] = False
    ink[:, ink.mean(0) > 0.5] = False
    ink &= ~long_strokes(ink, 150)
    out = int(0.08 * w)                                                # the dark edge of the page: upright strokes in the outer margins
    for zone in (np.s_[:, :out], np.s_[:, w - out:]):
        near = ink[zone]
        thick = near.copy()
        for d in range(1, 7):
            thick[d:] |= near[:-d]; thick[:-d] |= near[d:]
        ink[zone] = near & ~long_strokes(thick, 75)
    return ink, k


def _clear_edge(ink, gap=10):
    """Removes, row by row, the ink that hangs on the left border: the dark edge of a scan or of the table under a page."""
    h, w = ink.shape
    reach = int(0.14 * WIDTH)
    run, end = np.zeros(h, int), np.full(h, reach)
    for x in range(reach):
        run = np.where(ink[:, x], 0, run + 1)
        end = np.where((end == reach) & (run >= gap), x, end)
    end[~ink[:, :gap].any(1)] = 0
    ink[:, :reach] &= np.arange(reach)[None] >= end[:, None]


@once
def _column_marks(img, box):
    """The ink, its lines without the page number at the foot, the marks that open them, where each line starts, the scale."""
    ink, k = _column_ink(img, box)
    h, w = ink.shape
    whole, left = _lines(ink), _lines(ink[:, : 300 if w <= WIDTH else 450], 1)
    lines = left if len(left) > len(whole) else whole
    page, up = img.height * k, box[1] * k
    while len(lines) > 3 and up + lines[-1][0] > 0.9 * page and lines[-1][0] - lines[-2][1] > 0.012 * page:
        lines = lines[:-1]
    marks, starts = [], []
    for i, (a, b) in enumerate(lines):
        starts.append(next((x0 for x0, x1 in _runs(ink[a:b].any(0)) if ink[a:b, x0:x1].sum() >= 16 and x1 - x0 > 4), 0))
        m = _mark(ink, a, b)
        if m:
            marks.append((i, *m))
    return ink, lines, marks, starts, k


@once
def find_questions(img: Image.Image) -> list[Spot]:
    """Boxes of the questions of one page in reading order. The page should be straight (see pages.prepare)."""
    boxes, columns, spots = column_boxes(img), [], []
    for box in boxes:
        ink, lines, marks, starts, k = _column_marks(img, box)
        first = [(lines[m[0]], m) for m in _question_marks(marks, starts)]
        options = [m[1] for m in marks if m[4] == "bracket"]
        place = None
        if first:                                       # left and right edge of the numbers, where the text begins, height of a digit
            L, R, T = (float(np.median([m[j] for _, m in first])) for j in (1, 2, 3))
            place = L, R, T, float(np.median([_height(ink[a:b, m[1]:m[2]]) for (a, b), m in first]))
        own = [int(a + np.flatnonzero(ink[a:b, m[1]:m[2]].any(1))[0]) for (a, b), m in first]
        labels = [lines[m[0]] for m in marks if m[4] == "bracket" or place and _is_label(m, marks, place[1])]
        columns.append((ink, list(zip(lines, starts)), [line[0] for line, _ in first], own, options, place, k, labels))
    # a column without any number found: they stand as far from the options as in the other columns
    apart = [(p[0] - np.median(o), p[1] - np.median(o), p[2] - np.median(o), p[3]) for _, _, _, _, o, p, _, _ in columns if p and o]
    for c, (box, (ink, lines, tops, own, options, place, k, labels)) in enumerate(zip(boxes, columns)):
        if place is None and options and apart:
            place = tuple(v + (np.median(options) if n < 3 else 0) for n, v in enumerate(np.median(apart, axis=0)))
        if place:
            tops = sorted(tops + _in_margin(ink, lines, *place, own, labels))
        for q, top in enumerate(tops):
            bottom = tops[q + 1] - 4 if q + 1 < len(tops) else lines[-1][0][1] + 6
            spots.append(Spot(c, (box[0], max(box[1], box[1] + int((top - 8) / k)), box[2], min(box[3], box[1] + int(bottom / k))), (box[1] + top / k) / img.height))
    return spots


def _height(ink):
    rows = np.flatnonzero(ink.any(1))
    return rows[-1] - rows[0] + 1 if len(rows) else 0


def _in_margin(ink, lines, L, R, T, H, own, labels):
    """Numbers that did not look like one: the full stop got lost in a photo, a drawing stands beside it. The strip between
    the margin and the text holds nothing but question numbers and the beginnings of passages, whose next line starts in the margin as well."""
    x0, x1 = max(0, int(L) - 34), int(T) - 4
    strip, found = ink[: lines[-1][0][1], x0:x1], []
    for a, b in _runs(strip.any(1)):
        runs = [(l, r) for l, r in _runs(strip[a:b].any(0)) if strip[a:b, l:r].sum() >= 5]
        digits = [(l, r) for l, r in runs if _height(strip[a:b, l:r]) >= 0.6 * (b - a)]
        if not (0.65 * H <= b - a <= 1.45 * H) or not runs or strip[a:b].sum() < 40 or sum(r - l for l, r in digits) < 0.5 * (runs[-1][1] - runs[0][0]):
            continue
        if any(top < b and foot > a for top, foot in labels):     # the (a) (b) (c) (d) of directions
            continue
        l, r = runs[0][0] + x0, runs[-1][1] + x0
        edge = max(0, int(L) - 45)
        after = next((l_ + edge for (top, foot), _ in lines if top > b - 3 for l_, r_ in _runs(ink[top:foot, edge:].any(0)) if r_ - l_ > 4), 10 ** 6)
        if after >= T - 14 and not ink[a:b, r: r + 8].any() and abs(r - R) <= 28 and r - l <= 1.5 * (R - L) + 8 and ink[a:b, x1: x1 + 300].any(0).sum() > 40:
            line = next((top for (top, foot), _ in lines if top < b and foot > a), a)
            found.append((a, r - l, max(line, a - int(0.8 * H))))
    wide = [a for a, size, _ in found if size > 0.66 * (R - L)] + list(own)
    return [top for a, size, top in found if all(abs(a - t) > H for t in own) and (a in wide or size > 0.4 * (R - L) and a < min(wide, default=0))]


def _is_label(m, marks, R):
    """An (a) (b) (c) (d) of the directions, printed in the margin, that did not look like one: its neighbours did."""
    near = [b[2] for b in marks if b[4] == "bracket" and abs(b[1] - m[1]) <= 8 and abs(b[0] - m[0]) <= 6]
    return len(near) >= 2 and abs(np.median(near) - m[2]) < abs(m[2] - R)


def _letters(marks, below):
    """Options printed as A. B. C. D. look like numbers. They stand below one another, and something shorter stands further left."""
    lists = [m for m in marks if m[4] == "number" and sum(abs(b[1] - m[1]) <= 8 and abs(b[0] - m[0]) <= 6 and abs(below(b) - b[1]) <= 14 for b in marks) >= 2]
    edge = min((m[1] for m in lists), default=0) - 12
    return [m[1] for m in lists] if len(lists) >= 4 and any(m[1] < edge and m[2] - m[1] <= 100 and below(m) >= m[3] - 14 for m in marks) else []


def _question_marks(marks, starts):
    """The marks that are question numbers, among all marks that open a line: (line, left, right, text begins, look)."""
    below = lambda m: starts[m[0] + 1] if m[0] + 1 < len(starts) else 10 ** 6
    numbers = [m for m in marks if m[4] == "number" and abs(below(m) - m[1]) > 14]      # the line below a number is set in; in a list A. B. C. it is not
    brackets = [m[1] for m in marks if m[4] == "bracket"] or _letters(marks, below)
    if brackets:                                        # numbers stand left of the options
        edge = np.percentile(brackets, 50) - 12
        numbers = [m for m in numbers if m[1] < edge]
    if not numbers:                                     # every full stop lost, or Q.12 without one: short marks left of the options, with the next line set in
        numbers = [m for m in marks if m[4] == "other" and brackets and m[1] < edge and m[2] - m[1] <= 100 and below(m) >= m[3] - 14]
    if not numbers:
        return []
    # the leftmost group of number marks; statement numbers stand further right
    left = min(m[1] for m in numbers)
    group = [m for m in numbers if m[1] <= left + 40]
    middle = np.median([m[2] for m in group])
    first = [m for m in group if abs(m[2] - middle) <= 30]
    wide = [m for m in first if m[2] - m[1] > 0.66 * max(n[2] - n[1] for n in first)]
    first = [m for m in first if m in wide or m[0] < wide[0][0]]            # after 51. a single letter or digit in the margin is a list
    # broken or smudged numbers: the same place, white space at the same spot, the next line set in; 9. may be followed by 10.
    L, R, T = (float(np.median([m[j] for m in first])) for j in (1, 2, 3))
    have = {m[0] for m in first}
    first += [m for m in marks if m[0] not in have and m[4] != "bracket" and not _is_label(m, marks, R) and abs(m[2] - R) <= 12 and abs(m[3] - T) <= 14
              and m[1] >= left - 30 and 0.4 * (R - L) <= m[2] - m[1] <= R - L + 26 and below(m) >= T - 14]
    return sorted(first)


@once
def extents(img: Image.Image) -> list[list[int]]:
    """Where the print of each column begins and ends, without the page number at the foot."""
    out = []
    for box in column_boxes(img):
        _, lines, _, _, k = _column_marks(img, box)
        out.append([box[1] + int(lines[0][0] / k), box[1] + int(lines[-1][1] / k)] if lines else [box[1], box[3]])
    return out


def _rules(ink, thick=12, most=110):
    """The level lines of tables and frames: flat, longer than any stroke of a letter, and not quite level in a scan."""
    def wider(a):
        b = a.copy(); b[1:] |= a[:-1]; b[:-1] |= a[1:]
        return b
    flat = ink & ~long_strokes(ink, thick)
    return flat & wider(wider(long_strokes(wider(flat).T, most).T))


def printed_lines(img: Image.Image) -> list[list[list[int]]]:
    """For every column its print, line by line and strip by strip: [top, bottom, how many pixels of its length hold ink, strip].
    Rules of tables and frames are taken out first."""
    boxes, out = column_boxes(img), []
    for box, (_, foot) in zip(boxes, extents(img)):
        ink, k = _column_ink(img, box)
        h, w = ink.shape
        ink = ink & ~_rules(ink) & ~_rules(ink.T, most=90).T
        cuts, found = np.linspace(0, w, STRIPS + 1).astype(int), []
        for n, (x0, x1) in enumerate(zip(cuts, cuts[1:])):
            strip = ink[:, x0:x1]
            for a, b in _lines(strip, 1):
                cover = int(strip[a:b].any(0).sum())
                if box[1] + a / k <= foot and cover > 5:
                    found.append([round(box[1] + a / k), round(box[1] + b / k), round(cover / k), n])
        out.append(sorted(found))
    return out
