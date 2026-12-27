"""Several readings of the same question, one result: settled place by place, not passage by passage.

The first reading comes from the whole column, the second from the page as a whole, the others from the question
alone, enlarged. At every place the majority decides. Three rules come from watching models read: they skip lines more
often than they invent them, so a longer stretch needs only two readings that have it, however many lack it; a small
sign that is lost from afar is lost in every look from afar, so an enlarged picture has to confirm what the majority
says; and a place without a majority is never settled by guessing, it goes to the student as a warning.
"""
from __future__ import annotations

import difflib
import re
from collections import Counter
from dataclasses import dataclass, field

from .bare import bare, bare_option, tidy_markup
from .compare import tokens

_UNIT = re.compile(r"\$[^$\n]+\$|[^\s$]+")
LONG = 3                          # so many words in a row are a skipped stretch, not a misread place


_DOT = re.compile(r"(?m)^\s*[-–•·▪*](?=\s+[(\"'“‘]?[A-Za-z]{2})")        # in front of a list item, not a minus


def _one_sign(b):
    return re.sub(r"\\?(?:emptyset|varnothing)|∅", "φ", b)          # on paper the empty set is often a phi, and nobody can tell


def _units(text):
    """[(start, end, bare form)] for every word and formula; pieces nobody hears are left out."""
    dots = {m.end() for m in _DOT.finditer(text)}
    return [(m.start(), m.end(), b) for m in _UNIT.finditer(text) if m.end() not in dots and (b := _one_sign(bare(m.group(0))))]


def _by_columns(text, heads=False):
    """Two lists side by side, read as a table, in the order of somebody who reads the left list first and then the right one.
    heads: both headings come first, and then the lists."""
    def in_turn(rows):
        k = 1 if heads and len(rows) > 2 else 0
        return [c for r in rows[:k] for c in r] + [r[i] for i in range(max(map(len, rows), default=0)) for r in rows[k:] if i < len(r)]
    out, rows = [], []
    for line in text.split("\n") + [""]:
        if line.count("|") > 1:
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
        elif rows and not line.strip():
            continue
        else:
            out += in_turn(rows) + [line]
            rows = []
    out += in_turn(rows)
    return "\n".join(out)


def _same_lists(mine, other):
    """Is this the same text, with two lists read one after the other instead of side by side?"""
    a, b = mine.count("|") > 3, other.count("|") > 3
    say = lambda t, table, heads: [u[2] for u in _units(_by_columns(t, heads) if table else t)]
    return a != b and any(say(mine, a, h) == say(other, b, h) for h in (False, True))


def held(a, b):
    """How much of the text a stands in the text b, in the same order? 1.0 when b has all of it, and perhaps more."""
    x, y = ([s for s, _ in tokens(t) if s not in ".,:;?()"] for t in (a, b))
    return sum(m.size for m in difflib.SequenceMatcher(None, x, y, autojunk=False).get_matching_blocks()) / len(x) if x else 0.0


def alike(a, b):
    """How much two readings have in common, from 0 to 1, by words and formulas or by single signs: whichever says more."""
    def share(x, y):
        return difflib.SequenceMatcher(None, x, y, autojunk=False).ratio() if x and y else float(x == y)
    signs = lambda t: [s for s, _ in tokens(t) if s not in ".,:;?()"]
    return max(share([u[2] for u in _units(tidy_markup(a))], [u[2] for u in _units(tidy_markup(b))]), share(signs(a), signs(b)))


def _changes(mine, units, other):
    """Where another reading differs: [(first unit, last unit + 1, what stands there in the other reading)]."""
    theirs = _units(other)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [u[2] for u in units], [u[2] for u in theirs], autojunk=False).get_opcodes():
        if op == "equal":
            continue
        a = mine[units[i1][0]: units[i2 - 1][1]] if i2 > i1 else ""
        b = other[theirs[j1][0]: theirs[j2 - 1][1]] if j2 > j1 else ""
        if b and i1 == i2 and j1:                                 # what is put in brings its line break and its drawing along
            lead = other[theirs[j1 - 1][1]: theirs[j1][0]]
            b = ("\n[figure]\n" if "[figure]" in lead else "\n" if "\n" in lead else "") + b
        if bare(a) != bare(b):
            out.append((i1, i2, b))
    # 'k' '$\Omega$' against 'kΩ': neighbours that only cut the same characters differently
    return out


def _span(mine, units, i1, i2):
    if i2 > i1:
        return units[i1][0], units[i2 - 1][1]
    at = units[i1][0] if i1 < len(units) else len(mine)
    return at, at


def _with(mine, units, lo, hi, changes):
    """The stretch lo..hi of the first reading as another reading has it."""
    a, z = _span(mine, units, lo, hi)
    out, at = "", a
    for i1, i2, new in changes:
        s, e = _span(mine, units, i1, i2)
        out += mine[at:s] + (new + " " if i1 == i2 and new else new)
        at = e
    return (out + mine[at:z]).strip(" ")


@dataclass
class Settled:
    text: str
    open: list = field(default_factory=list)      # [[reading of the place, reading, reading], ...]
    changed: bool = False


def settle(mine: str, others: list[str], option: bool = False, witness=None, last: bool = True, near: list[bool] = ()) -> Settled:
    """mine: the first reading of one part of a question. others: up to three other readings of the same part.
    witness(candidate) says whether a version of the whole part carries exactly the numbers of the Hindi page.
    With one other reading every difference stays open; with more the majority decides. last: there will be no further look.
    near: which of the others come from an enlarged picture."""
    mine = tidy_markup(mine)
    others = [mine if _same_lists(mine, o) else o for o in map(tidy_markup, others)]
    same = [_one_sign(bare_option(o)) == _one_sign(bare_option(mine)) for o in others]
    if option and 1 + 2 * sum(same) > max(len(others), 2) and (not any(near) or any(s and c for s, c in zip(same, near))):
        return Settled(mine)
    units = _units(mine)
    found = [_changes(mine, units, o) for o in others]
    # stretches of the first reading that any close look disputes; touching ones belong together
    marks = sorted((i1, i2) for f in found for i1, i2, _ in f)
    groups = []
    for i1, i2 in marks:
        if groups and i1 <= groups[-1][1]:
            groups[-1][1] = max(groups[-1][1], i2)
        else:
            groups.append([i1, i2])
    out, at, result = "", 0, Settled(mine)
    for lo, hi in groups:
        a, z = _span(mine, units, lo, hi)
        first = mine[a:z]
        reads = [_with(mine, units, lo, hi, [c for c in f if lo <= c[0] and c[1] <= hi]) for f in found]
        if "$" in first + "".join(reads) and not re.search(r"\d", first) and all(_joined(r) == _joined(first) for r in reads):
            continue                                              # '$U m_f$' and 'U $m_f$'
        chosen = _decide(first, reads, mine, last, [r for r, c in zip(reads, near) if c])
        if chosen is None and witness:
            fits = [r for r in [first] + reads if witness(mine[:a] + r + mine[z:])]
            chosen = fits[0] if fits and all(bare(f) == bare(fits[0]) for f in fits) else None
        if chosen is None:
            result.open.append(_around(mine, units, lo, hi, [first] + reads))
            chosen = first
        if bare(chosen) != bare(first):
            result.changed = True
            before, put_in = out + mine[at:a], a == z and bool(chosen)
            if put_in:                                            # between two words: with room on both sides
                before = before.rstrip() if chosen[0].isspace() else before + " " if before and not before[-1].isspace() else before
            out = before + chosen + (" " if put_in else "")
            at = z
    result.text = (out + mine[at:]).strip() if result.changed else mine
    return result


def _joined(text):
    return re.sub(r"[\s{}$]", "", text)


def _decide(first, reads, whole, last=True, near=()):
    """What most readings have at one place, or None. near: the readings that come from an enlarged picture."""
    texts = [first, *reads]
    votes = Counter(map(bare, texts))
    long = max(texts, key=lambda t: (len(_words(t)), votes[bare(t)]))
    (most, n), = votes.most_common(1)
    new = next(t for t in texts if bare(t) == most)
    if len(_words(long)) - len(_words(new)) >= LONG and _inside(new, long):       # the majority lacks a longer stretch: skipped, or not printed?
        again = bare(long) in bare(whole.replace(first, " ", 1))                  # it stands somewhere else already
        if bare(long) == bare(first):
            if again:
                return new if n > 2 else None
            return first if votes[bare(long)] > 1 else None       # nobody else has seen it: perhaps made up
        if votes[bare(long)] > 1 and not again:
            return long
        if not last and not again:
            return None
    if n < 2 or n == sorted(votes.values())[-2:][0] and len(votes) > 1:
        return None
    if bare(new) != bare(first) and len(_words(new)) - len(_words(first)) >= LONG and most in bare(whole):
        return new if n > 2 else None                            # do the others repeat what is there already, or is it printed twice?
    return new if not near or any(bare(t) == most for t in near) else None      # seen from afar only


def _inside(short, long):
    a, b = [u[2] for u in _units(short)], iter(u[2] for u in _units(long))
    return all(x in b for x in a)


def _words(t):
    return [u for u in _units(t)]


def _around(mine, units, lo, hi, reads):
    """A place that is empty in one reading is heard with the word before it."""
    if all(r.strip() for r in reads) or not lo:
        return [r.strip() for r in reads]
    s, _ = _span(mine, units, lo - 1, lo)
    a, _ = _span(mine, units, lo, hi)
    return [(mine[s:a] + r).strip() for r in reads]
