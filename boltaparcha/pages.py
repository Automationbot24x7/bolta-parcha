"""Sort the pages of a scanned paper without using the model.

Official papers print every question twice: a Hindi page faces its English twin. Before any
page is sent to the model we want to know, for free, which pages are English, which are Hindi,
which hold both, and which are covers, blanks or rough-work pages.

The test is the headline. Devanagari letters hang from a continuous bar that runs the length of
every word, so a line of Hindi holds horizontal strokes about twice as long as the line is tall.
In a line of English the longest horizontal stroke is shorter than the line is tall.
"""
from __future__ import annotations

import functools
from dataclasses import dataclass, asdict

import numpy as np
from PIL import Image, ImageFilter

WORK_WIDTH = 1200          # every page is brought to this width before measuring
HEADLINE = 1.15            # longest horizontal stroke, in line heights, from which a line counts as Devanagari


@dataclass
class PageInfo:
    index: int             # 0-based page number in the PDF
    kind: str              # "blank", "text"
    script: str            # "english", "hindi", "mixed", "none"
    hindi_share: float     # share of text lines that look like Devanagari
    lines: int             # number of text lines measured
    ink: float             # share of dark pixels
    columns: int           # 1 or 2
    one_sided: float = 0.0 # share of text lines with much more ink at the top (upside down: at the bottom), a second sign of Devanagari

    def as_dict(self):
        return asdict(self)


def once(measure):
    """Remembers on the picture itself what was measured on it. The results are shared: nobody may change them in place."""
    @functools.wraps(measure)
    def get(img, *more):
        known = img.__dict__.setdefault("measured", {})
        key = (measure.__name__, *more)
        if key not in known:
            known[key] = measure(img, *more)
        return known[key]
    return get


def forget(img):
    img.__dict__.pop("measured", None)


@once
def _binary(img: Image.Image) -> np.ndarray:
    g = img.convert("L")
    h = max(1, round(g.height * WORK_WIDTH / g.width))
    a = np.asarray(g.resize((WORK_WIDTH, h), Image.BILINEAR), dtype=np.float32)
    # paper is not evenly bright: compare each pixel with the brightness around it
    small = np.asarray(Image.fromarray(a.astype(np.uint8)).resize((WORK_WIDTH // 24, max(1, h // 24)), Image.BILINEAR))
    pad = np.pad(small, 3, mode="edge").astype(np.float32)
    local = np.max([np.roll(np.roll(pad, i, 0), j, 1) for i in (-2, 0, 2) for j in (-2, 0, 2)], axis=0)[3:-3, 3:-3]
    paper = np.asarray(Image.fromarray(local.astype(np.uint8)).resize((WORK_WIDTH, h), Image.BILINEAR), dtype=np.float32)
    return a < paper * 0.62


def _bands(rows: np.ndarray, low: int):
    """Runs of consecutive rows that hold ink."""
    on = rows > low
    edges = np.flatnonzero(np.diff(np.concatenate(([0], on.view(np.int8), [0]))))
    return list(zip(edges[::2], edges[1::2]))


def _line_strokes(block: np.ndarray, dark: np.ndarray):
    """For every text line in a block: its longest horizontal stroke in line heights, its width, and how much
    darker the darkest row of its upper half is than the darkest row of its lower half."""
    out = []
    for top, bottom in _bands(block.sum(1), 2):
        height = bottom - top
        if height < 9 or height > 70:
            continue
        band = block[top:bottom]
        width = int(band.any(0).sum())
        if width < 60:
            continue
        runs = np.array([_longest_run(row) for row in band])
        # printed rules (table borders, underlines) are one long unbroken stroke: leave those rows out
        text = runs < 0.4 * block.shape[1]
        rows = np.where(text, dark[top:bottom].sum(1), 0)
        upper, lower = rows[: height // 2 + 1].max(), rows[(height + 1) // 2:].max()
        out.append((runs[text].max(initial=0) / height, width, upper / max(lower, 1)))
    return out


def _longest_run(row: np.ndarray) -> int:
    if not row.any():
        return 0
    edges = np.flatnonzero(np.diff(np.concatenate(([0], row.view(np.int8), [0]))))
    return int((edges[1::2] - edges[::2]).max())


def _columns(ink: np.ndarray) -> int:
    """Two-column pages have an almost empty strip (or a thin rule) near the middle."""
    h, w = ink.shape
    mid = ink[int(h * 0.12):int(h * 0.88), int(w * 0.44):int(w * 0.56)]
    side = ink[int(h * 0.12):int(h * 0.88), int(w * 0.15):int(w * 0.40)]
    if side.mean() < 0.004:
        return 1
    # the emptiest 1.5 % wide strip in the middle
    k = max(4, int(w * 0.015))
    prof = np.convolve(mid.mean(0), np.ones(k) / k, mode="valid")
    return 2 if prof.min() < 0.18 * side.mean() else 1


def _measured(core, dark):
    cols, m = _columns(core), core.shape[1] // 2
    sides = [slice(None)] if cols == 1 else [slice(0, m - 6), slice(m + 6, None)]
    return cols, [r for s in sides for r in _line_strokes(core[:, s], dark[:, s])]


def look_at_page(img: Image.Image, index: int = 0) -> PageInfo:
    ink = _binary(img)
    h, w = ink.shape
    inner = slice(int(h * 0.03), int(h * 0.97)), slice(int(w * 0.03), int(w * 0.97))
    core, share = ink[inner], float(ink[inner].mean())
    grey = np.asarray(img.convert("L").resize((w, h), Image.BILINEAR), dtype=np.float32)
    dark = np.clip(np.percentile(grey, 90) - grey, 0, None)[inner]
    cols, strokes = _measured(core, dark)
    if len(strokes) < 5 and share > 0.01:                    # the print stands in a frame or in a table, whose lines join everything
        cols, strokes = _measured(core & ~long_strokes(core, 60) & ~long_strokes(core.T, int(0.4 * core.shape[1])).T, dark)
    if len(strokes) < 5 or share < 0.004:
        return PageInfo(index, "blank", "none", 0.0, len(strokes), round(share, 4), cols)
    weight = sum(r[1] for r in strokes)
    hindi = sum(r[1] for r in strokes if r[0] >= HEADLINE) / weight
    script = "hindi" if hindi >= 0.44 else "english" if hindi <= 0.34 else "mixed"
    one_sided = max(sum(r[1] for r in strokes if r[2] > 1.08), sum(r[1] for r in strokes if r[2] < 1 / 1.08)) / weight
    return PageInfo(index, "text", script, round(hindi, 3), len(strokes), round(share, 4), cols, round(one_sided, 3))


def sort_pages(images) -> list[PageInfo]:
    """Look at every page, then let the neighbours settle the unclear ones (the pages alternate)."""
    info = [look_at_page(img, i) for i, img in enumerate(images)]
    if in_two_languages(info):
        return info
    if _bad_copy(info):
        info = [look_at_page(prepare(img), i) for i, img in enumerate(images)]
        _by_neighbours(info)
    for i in range(1, len(info) - 1):
        p = info[i]
        if p.script != "mixed":
            continue
        around = {info[i - 1].script, info[i + 1].script}
        if around == {"english"}:
            p.script = "hindi"
        elif around == {"hindi"}:
            p.script = "english"
    text = [p for p in info[1:] if p.kind == "text"]
    if text and sum(p.script == "hindi" for p in text) < 0.25 * len(text):
        # a paper in English only: a page full of underlined words can look like Hindi headlines
        for p in text:
            p.script = "english"
    return info


def in_two_languages(info):
    """Hindi and English on every page: most pages measure in the middle, and odd and even pages do not differ."""
    text = [p for p in info if p.kind == "text" and p.index]
    sides = [sorted(p.hindi_share for p in text if p.index % 2 == k) for k in (0, 1)]
    if not all(sides) or sum(0.25 <= p.hindi_share <= 0.75 for p in text) < 0.5 * len(text):
        return False
    return abs(sides[0][len(sides[0]) // 2] - sides[1][len(sides[1]) // 2]) < 0.3


def _bad_copy(info):
    """On a copy of a copy the letters run together, and English lines get long strokes like Hindi ones."""
    text = [p for p in info if p.kind == "text" and p.index]
    return sum(p.hindi_share >= 0.34 and p.one_sided < 0.3 for p in text) > 0.1 * len(text)


def _by_neighbours(info):
    """The dark upper edge of Hindi lines survives bad copying better than the long strokes. It is compared with the
    pages before and after, because the languages alternate."""
    text = [p for p in info if p.kind == "text" and p.index]
    for p in text:
        around = [q.one_sided for q in text if abs(q.index - p.index) == 1]
        other = sum(around) / len(around) if around else 0.3
        apart = abs(p.one_sided - other) > 0.12
        hindi = p.one_sided > other if apart else p.one_sided >= 0.3
        p.script, p.hindi_share = ("hindi", 1.0) if hindi else ("english", 0.0)
    if info[0].one_sided < 0.3:
        info[0].script, info[0].hindi_share = "english", 0.0


def twin_of(info: list[PageInfo], i: int) -> int | None:
    """The Hindi page that carries the same questions as English page i: the facing page, if there is one.
    The cover (page 0) is never a twin. Whether two pages really belong together is checked again
    later by their question numbers."""
    for j in (i - 1, i + 1):
        if 0 < j < len(info) and info[j].script == "hindi" and info[j].kind == "text":
            # the page before is the usual place; accept the page after only when the paper starts in English
            if j == i - 1 or i == 1 or info[i - 1].script != "hindi":
                return j
    return None


# ------------------------------------------------------------------------------------------------ photos

def _edge_line(a: np.ndarray, side: str):
    """The straight edge between a dark surrounding and the brighter page, seen from one side of the picture:
    (slope, offset) of position over the other axis, or None when the page runs to the border on this side."""
    v = {"left": a, "right": a[:, ::-1], "top": a.T, "bottom": a[::-1].T}[side]
    n, w = v.shape
    reach, step = int(w * 0.30), max(2, w // 130)
    before = np.maximum.accumulate(v[:, :reach], axis=1)              # brightest so far, coming from outside
    after = np.stack([np.roll(v, -k, axis=1)[:, :reach] for k in range(step, 3 * step)]).min(0)
    hit = after > before * 1.22 + 6
    rows = np.flatnonzero(hit.any(1))
    rows = rows[(rows > n * 0.06) & (rows < n * 0.94)]
    if len(rows) < 0.45 * n:
        return None
    pos = hit[rows].argmax(1) + step / 2.0
    k = np.polyfit(rows, pos, 1)
    for _ in range(8):                                                # leave out what does not lie on the line
        off = np.abs(np.polyval(k, rows) - pos)
        keep = off <= max(1.5, np.median(off) * 2.2)
        if keep.sum() < 0.35 * n:
            return None
        k = np.polyfit(rows[keep], pos[keep], 1)
    if np.mean(np.abs(np.polyval(k, rows) - pos) < 0.014 * w) * len(rows) < 0.45 * n:
        return None
    return (k[0], k[1]) if side in ("left", "top") else (-k[0], w - 1 - k[1])


def page_corners(img: Image.Image):
    """Corners of a page that lies on a darker table, in pixels, clockwise from the top left. None when no such page is seen."""
    k = 420 / img.width
    small = img.convert("L").resize((420, round(img.height * k)), Image.BOX).filter(ImageFilter.GaussianBlur(1))
    a = np.asarray(small, dtype=np.float32)
    h, w = a.shape
    e = {s: _edge_line(a, s) for s in ("left", "right", "top", "bottom")}
    if sum(v is not None for v in e.values()) < 2:
        return None
    left, right = e["left"] or (0.0, 0.0), e["right"] or (0.0, w - 1.0)
    top, bottom = e["top"] or (0.0, 0.0), e["bottom"] or (0.0, h - 1.0)

    def cross(v, u):                                                  # x = v0 y + v1 meets y = u0 x + u1
        y = (u[0] * v[1] + u[1]) / (1 - u[0] * v[0])
        return v[0] * y + v[1], y
    c = np.array([cross(left, top), cross(right, top), cross(right, bottom), cross(left, bottom)]) / k
    area = 0.5 * abs(sum(c[i][0] * c[(i + 1) % 4][1] - c[(i + 1) % 4][0] * c[i][1] for i in range(4)))
    if area < 0.4 * img.width * img.height:
        return None
    return c


def cut_out(img: Image.Image) -> Image.Image:
    """A page photographed on a table: cut out and seen from straight above."""
    c = page_corners(img)
    if c is None:
        return img
    d = lambda i, j: float(np.hypot(*(c[i] - c[j])))
    W, H = round((d(0, 1) + d(3, 2)) / 2), round((d(0, 3) + d(1, 2)) / 2)
    rows, target = [], [(0, 0), (W, 0), (W, H), (0, H)]
    for (x, y), (u, v) in zip(target, c):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
    k = np.linalg.solve(np.array(rows, float), np.array(c, float).ravel())
    return img.convert("L").transform((W, H), Image.PERSPECTIVE, tuple(k), Image.BICUBIC)


def even_light(img: Image.Image) -> Image.Image:
    """Shadows and lamp light taken out: every spot is measured against the brightness of the paper around it."""
    g = img.convert("L")
    a = np.asarray(g, dtype=np.float32)
    gw, gh = 36, max(8, round(36 * g.height / g.width))
    small = np.asarray(g.resize((gw * 8, gh * 8), Image.BOX), dtype=np.float32).reshape(gh, 8, gw, 8).transpose(0, 2, 1, 3).reshape(gh, gw, 64)
    paper = np.percentile(small, 80, axis=2)
    lo, hi = np.percentile(paper, 6), np.percentile(paper, 92)
    if lo > 0.80 * hi:
        return img
    paper = np.maximum(paper, 0.36 * hi)
    field = np.asarray(Image.fromarray(_smooth(paper).astype(np.float32)).resize(g.size, Image.BICUBIC))
    return Image.fromarray((a / np.maximum(field, 1) * 226).clip(0, 255).astype(np.uint8))


def _smooth(p):
    q = np.pad(p, 1, mode="edge")
    return sum(np.roll(np.roll(q, i, 0), j, 1) for i in (-1, 0, 1) for j in (-1, 0, 1))[1:-1, 1:-1] / 9


def sideways(img: Image.Image) -> bool:
    """Do the lines of print run up and down? Letters stand close together along a line and far apart across the lines,
    so ink that is joined over small gaps reaches further along the lines."""
    wide = img.width > img.height
    ink = _binary(img.rotate(90, expand=True) if wide else img)
    h, w = ink.shape
    ink = ink[int(h * 0.05): int(h * 0.95), int(w * 0.05): int(w * 0.95)]
    ink = ink & ~long_strokes(ink, 60) & ~long_strokes(ink.T, 200).T

    def reach(a, gap=9):
        c = np.cumsum(np.pad(a.astype(np.int32), ((0, 0), (gap, 0))), axis=1)
        joined = np.pad(c[:, gap:] - c[:, :-gap] > 0, ((0, 0), (1, 0)))
        return joined.sum() / max(1, (joined[:, 1:] & ~joined[:, :-1]).sum()) - gap
    upright_now = reach(ink) > 0.85 * reach(ink.T)           # the ratio is 1.1 and more on 180 upright pages, 0.63 and less on turned ones
    return upright_now if wide else not upright_now


def ragged_left(img: Image.Image) -> float:
    """How much of the white at the ends of the lines is on the left: about 0.3 on an upright page, whose lines begin
    in one place and end anywhere, and about 0.8 on a page that stands on its head."""
    ink = _binary(img)
    h, w = ink.shape
    core = (ink & ~long_strokes(ink, 60))[int(h * 0.06): int(h * 0.92), int(w * 0.05): int(w * 0.95)]
    half = core.shape[1] // 2
    left = right = 0.0
    for part in ([core[:, :half - 6], core[:, half + 6:]] if _columns(core) == 2 else [core]):
        ends = [np.flatnonzero(part[a:b].sum(0) > 1)[[0, -1]] for a, b in _rows(part) if (part[a:b].sum(0) > 1).sum() > 8]
        if len(ends) >= 4:
            ends = np.array(ends)
            left += np.clip(ends[:, 0] - np.percentile(ends[:, 0], 5), 0, None).sum()
            right += np.clip(np.percentile(ends[:, 1], 95) - ends[:, 1], 0, None).sum()
    return float(left / max(1.0, left + right))


def booklet(img: Image.Image) -> list[Image.Image]:
    """An open booklet, two pages in one picture, becomes two pictures."""
    if img.width < 1.2 * img.height or sideways(img):
        return [img]
    ink = _binary(img)
    h, w = ink.shape
    k, lo = max(4, int(w * 0.012)), int(w * 0.45)
    prof = np.convolve(ink[int(h * 0.1): int(h * 0.9), lo: int(w * 0.55)].mean(0), np.ones(k) / k, mode="valid")
    x = round((lo + int(np.argmin(prof)) + k / 2) / w * img.width)
    return [img.crop((0, 0, x, img.height)), img.crop((x, 0, img.width, img.height))]


def prepare(img: Image.Image) -> Image.Image:
    """Everything that is done to a page before anybody reads it. A clean scan comes through unchanged."""
    return upright(straighten(even_light(cut_out(img))))


def tilt(img: Image.Image) -> float:
    """How far a scan is turned, in degrees: the angle at which the text lines are sharpest."""
    w = 700
    a = img.convert("L").resize((w, round(img.height * w / img.width)), Image.BILINEAR)
    h = a.height
    a = Image.fromarray((np.asarray(a) < np.percentile(np.asarray(a), 90) * 0.72).astype(np.uint8) * 255)
    a = a.filter(ImageFilter.GaussianBlur(0.7))         # turning blurs a little: without this, "not turned" would always look sharpest
    box = (int(w * 0.06), int(h * 0.06), int(w * 0.94), int(h * 0.94))

    def sharp(deg):
        r = np.asarray(a.rotate(deg, Image.BILINEAR, fillcolor=0).crop(box), dtype=np.float32).sum(1)
        return float(((r[1:] - r[:-1]) ** 2).sum())
    best = max((x / 4 for x in range(-10, 11)), key=sharp)
    return max((best + x / 16 for x in range(-3, 4)), key=sharp)


def straighten(img: Image.Image) -> Image.Image:
    """The page turned so that its lines are level. Pages that are straight already stay untouched."""
    deg = tilt(img)
    if abs(deg) < 0.12:
        return img
    g = img.convert("L")
    return g.rotate(deg, Image.BICUBIC, fillcolor=int(np.percentile(np.asarray(g), 80)))


def lean(img: Image.Image) -> float:
    """How far the uprights of a page lean, in pixels sideways per pixel of height: the shift at which stems, margins
    and the line between the columns are sharpest."""
    w = 700
    a = np.asarray(img.convert("L").resize((w, round(img.height * w / img.width)), Image.BILINEAR), dtype=np.float32)
    h = len(a)
    a = (a < np.percentile(a, 90) * 0.72).astype(np.float32)[int(h * 0.06): int(h * 0.94)]
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float32)
    y = np.arange(len(a)) - len(a) / 2
    x0, x1 = int(w * 0.07), int(w * 0.93)

    def sharp(k):
        total = np.zeros(x1 - x0, np.float32)
        for row, d in zip(a, np.round(k * y).astype(int)):
            total += row[x0 + d: x1 + d] if x0 + d >= 0 and x1 + d <= w else 0
        return float(((total[1:] - total[:-1]) ** 2).sum())
    best = max((i * 0.005 for i in range(-10, 11)), key=sharp)
    return max((best + i * 0.00125 for i in range(-3, 4)), key=sharp)


def upright(img: Image.Image) -> Image.Image:
    """Rows moved sideways until the margins stand straight. A page that leans by less than a hundredth of its width stays untouched."""
    k = lean(img)
    if abs(k) * img.height < 0.009 * img.width:
        return img
    g = img.convert("L")
    return g.transform(g.size, Image.AFFINE, (1, k, -k * g.height / 2, 0, 1, 0), Image.BICUBIC, fillcolor=int(np.percentile(np.asarray(g), 80)))


def _rule(img: Image.Image, width=1000) -> float | None:
    """Position (0 to 1) of the printed line between two columns, or None. The line is the one thing near the
    middle that is black almost all the way down; a slightly tilted scan is allowed for."""
    small = img.convert("L").resize((width, round(img.height * width / img.width)), Image.BILINEAR)
    a = np.asarray(small, dtype=np.float32)
    lo, hi = int(width * 0.36), int(width * 0.64)
    strip = a[:, lo:hi]
    # darker than what stands a little to the left and to the right of it
    side = np.minimum(np.roll(strip, 6, axis=1), np.roll(strip, -6, axis=1))
    line = (strip < side - 22)
    line = line | np.roll(line, 1, axis=1) | np.roll(line, -1, axis=1)
    h = line.shape[0]
    parts = np.array_split(np.arange(int(h * 0.08), int(h * 0.92)), 12)
    share = np.array([line[p].mean(0) for p in parts])              # 12 bands x positions
    score = np.where(share > 0.62, 1.0, 0.0) + 0.05 * share
    total, back = score[0].copy(), []                                # the line may lean or bend a little from band to band
    for row in score[1:]:
        near = np.stack([np.roll(total, d) for d in (-3, -2, -1, 0, 1, 2, 3)])
        back.append(near.argmax(0)); total = near.max(0) + row
    k = int(total.argmax())
    if total[k] < 5:
        return None
    path = [k]
    for b in reversed(back):
        k = (k - (int(b[k]) - 3)) % len(total); path.append(k)
    on = [x for x, row in zip(reversed(path), share) if row[x] > 0.62]
    return (lo + float(np.median(on)) + 0.5) / width


@once
def column_boxes(img: Image.Image) -> list[tuple[int, int, int, int]]:
    """Where to read, in reading order and in pixels: one box for a full-width page, two for a two-column page.
    Directions or a passage that run across both columns get a box of their own, with the columns above and below it apart.
    The cut follows the printed line between the columns; without a line it takes the emptiest strip in the middle."""
    W, H = img.size
    ink = _binary(img)
    h, w = ink.shape
    strokes = long_strokes(ink, 60)
    ink = ink & ~strokes                                                     # without the line itself
    x, gap = _rule(img), 0.0025
    if x is not None and _table(img, x):                               # the line belongs to a table
        return [(0, 0, W, H)]
    if x is None:
        gap, core = 0, ink[int(h * 0.03):int(h * 0.97), int(w * 0.03):int(w * 0.97)]
        if img.__dict__.get("one_column"):                                    # the other pages of this paper say so
            return [(0, 0, W, H)]
        if _columns(core) == 2:
            k, lo = max(4, int(w * 0.015)), int(w * 0.44)
            prof = np.convolve(ink[int(h * 0.12):int(h * 0.88), lo:int(w * 0.56)].mean(0), np.ones(k) / k, mode="valid")
            x = (lo + int(np.argmin(prof)) + k / 2) / w
        else:
            x = _part_way(ink, img)                                                # columns on a part of the page only
    if x is None:
        return [(0, 0, W, H)]
    boxes = []
    for a, b, cut in _parts(ink, x, strokes if gap else None):
        a, b = round(a * H / h), round(b * H / h)
        boxes += [(0, a, W, b)] if cut is None else [(0, a, int(W * (cut - gap)), b), (int(W * (cut + gap)), a, W, b)]
    return boxes


def _parts(ink, x, strokes=None):
    """The page from top to bottom: [(top, bottom, where to cut it, None for a part across the whole width)]."""
    h, w = ink.shape
    parts, top = [], 0
    for a, b in _across(ink, x, strokes) + [(h, h)]:
        if a - top > 0.02 * h or not b > a:
            parts.append([top, a, False])
        elif a > top:
            a = top
        if b > a:
            parts.append([a, b, True])
        top = b
    lines = [l for l in _crossings(ink, x, strokes) if l[0] < 0.88 * h]
    if len(parts) > 1 or strokes is None:                # columns next to a wide part need print on both sides and nothing across
        sides = np.s_[int(0.05 * w): int((x - 0.01) * w)], np.s_[int((x + 0.01) * w): int(0.95 * w)]
        some = strokes is None and any(l[2] for l in lines)
        for p in parts:
            foot = min(p[1], int(0.88 * h)) if p[1] == h else p[1]
            left, right = (ink[p[0]: foot, s] for s in sides)
            p[2] = p[2] or min(len(_rows(left)), len(_rows(right))) < 3 or some and _options_only(left, right) or len(parts) > 1 and any(l[2] and p[0] <= l[0] < p[1] for l in lines)
    lines = [l for l in _crossings(ink, x) if l[0] < 0.88 * h]
    whole = []
    for a, b, wide in parts:
        cut = None if wide else x if strokes is not None else _strip(ink, x, [l for l in lines if a <= l[0] < b])
        if whole and whole[-1][2] is None and cut is None:
            whole[-1][1] = b
        else:
            whole.append([a, b, cut])
    return [tuple(p) for p in whole if p[1] > p[0]]


def _rows(part):
    return [(a, b) for a, b in _bands(part.sum(1), 1) if b - a >= 9]


def _options_only(left, right):
    """Options printed side by side, (a) .. (b) .., look like two columns. But then the right side has hardly a long line,
    and every line on it stands at the height of a line on the left."""
    a, b = _rows(left), _rows(right)
    long = min(sum(np.ptp(np.flatnonzero(part[t:u].any(0))) > 0.6 * part.shape[1] for t, u in rows) for part, rows in ((left, a), (right, b)))
    level = sum(any(abs(t + u - v - w) < 0.5 * max(u - t, w - v) for v, w in a) for t, u in b)
    return long < 3 and level >= 0.8 * len(b)


def _crossings(ink, x, strokes=None):
    """The lines of print next to the cut: [(top, bottom, does it run across?)]. Only a narrow window is looked at,
    so that lines that are not quite level do no harm. Where the printed line between the columns stands, nothing runs across."""
    h, w = ink.shape
    c, near = int(x * w), ink[:, int((x - 0.06) * w): int((x + 0.06) * w)]
    ruled = np.zeros(h, bool)
    if strokes is not None:
        ruled = strokes[:, c - int(0.03 * w): c + int(0.03 * w)].any(1)
        for a, b in _bands(~ruled, 0):                                        # small holes in the line
            if b - a < 40:
                ruled[a:b] = True
    out = []
    for a, b in _bands(near.sum(1), 1):
        if b - a < 9 or b - a > 80 or a == 0 or near[a:b].mean() > 0.6:       # dirt, a drawing, the dark edge of the page
            continue
        if ruled[a:b].mean() > 0.5:
            out.append((a, b, False)); continue
        cols = ink[a:b, c - int(0.03 * w): c + int(0.03 * w)].any(0)
        mid, reach = len(cols) / 2, 0.006 * w                                  # white that touches the cut
        white = max((n - m for m, n in _bands(~cols, 0) if m <= mid + reach and n >= mid - reach), default=0)
        out.append((a, b, white < 0.012 * w))
    return out


def _strip(ink, x, lines):
    """The middle of the white strip that these lines leave open near the cut, at the same place all the way down. None if there is none."""
    h, w = ink.shape
    if len(lines) < 5:
        return x
    left = int((x - 0.04) * w)
    hits = np.array([ink[a:b, left: int((x + 0.04) * w)].any(0) for a, b, _ in lines]).sum(0)
    for most in (0, 1, 0.07 * len(lines)):
        free = [s for s in _bands(hits <= most, 0) if s[1] - s[0] >= 0.009 * w]
        if free:
            a, b = min(free, key=lambda s: max(0, s[0] - (x * w - left), x * w - left - s[1]))
            return (left + (a + b) / 2) / w
    return None


def _across(ink, x, strokes=None):
    """Bands of the page, as (top, bottom) rows, in which at least two lines run across the cut."""
    h, w = ink.shape
    lines, out = [l for l in _crossings(ink, x, strokes) if l[1] < 0.95 * h], []
    i = 0
    while i < len(lines):
        if not lines[i][2]:
            i += 1; continue
        j = i
        while j + 1 < len(lines) and (lines[j + 1][2] or j + 2 < len(lines) and lines[j + 2][2] and lines[j + 2][0] - lines[j][1] < 0.05 * h):
            j += 1
        if sum(l[2] for l in lines[i:j + 1]) >= 2:
            rows = ink.sum(1)

            def calm(lo, hi):                                                 # the emptiest rows between two lines
                part = np.convolve(rows[lo:hi], np.ones(3), mode="same") if hi - lo > 3 else rows[lo:hi]
                best = np.flatnonzero(part == part.min()) if len(part) else [0]
                return lo + int(best[len(best) // 2])
            top = calm(lines[i - 1][1], lines[i][0]) if i else 0
            bottom = calm(lines[j][1], lines[j + 1][0]) if j + 1 < len(lines) else h
            out.append((top, bottom))
        i = j + 1
    return out


def _table(img, x, top=0.0, bottom=1.0):
    """Do printed lines cross the cut, as between the rows of a table? They can be so thin that only the full picture shows them."""
    W, H = img.size
    near = np.asarray(img.convert("L").crop((int((x - 0.05) * W), int(top * H), int((x + 0.05) * W), int(bottom * H))), dtype=np.float32)
    across = (near < 0.8 * np.percentile(near, 90)).mean(1) > 0.85
    return len(_bands(across.astype(np.int32), 0)) >= 3


def _part_way(ink, img):
    """The cut of a page that has two columns only on a part of its height, or None."""
    h, w = ink.shape
    best = {}
    for x in np.arange(0.45, 0.56, 0.005):
        run = []
        for a, b, cross in _crossings(ink, x) + [(h, h, True)]:
            if not cross:
                run.append((a, b)); continue
            if len(run) >= 8 and run[-1][1] - run[0][0] > 0.16 * h:
                part = ink[run[0][0]: run[-1][1]]
                if _table(img, x, run[0][0] / h - 0.01, run[-1][1] / h + 0.01):
                    run = []; continue
                left, right = part[:, int(0.1 * w): int((x - 0.02) * w)], part[:, int((x + 0.02) * w): int(0.9 * w)]
                least = min(len(_rows(left)), len(_rows(right)))
                if least >= 6 and not _options_only(left, right):
                    best.setdefault(least, []).append(float(x))
            run = []
    return float(np.median(best[max(best)])) if best else None                # the middle of the white strip


def long_strokes(ink, most):
    """Pixels that belong to an upright run of ink longer than any letter is high."""
    h, w = ink.shape
    flat = np.zeros((w, h + 1), bool)                       # column after column, with a gap behind each
    flat[:, :h] = ink.T
    flat = flat.ravel()
    turns = np.flatnonzero(np.diff(flat, prepend=False))
    start, end = turns[::2], turns[1::2]
    long = end - start > most
    marks = np.zeros(flat.size, np.int8)
    marks[start[long]] = 1
    marks[end[long]] = -1
    return np.cumsum(marks, dtype=np.int8).astype(bool).reshape(w, h + 1)[:, :h].T
