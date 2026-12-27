"""Questions that are answered in writing: '(a) Explain ... 8 (b) Discuss ... 8'. Their parts are compared one by one, and the marks at the right
edge of the page apart from the words, because the model meets them at different places: behind the part, behind the next letter, or in a table."""
from __future__ import annotations

import re
from collections import Counter

from .gaps import alike
from .settle import Settled, settle
from .split import _EACH, _SUM, _find_marks, worth

_LETTER = re.compile(r"(?m)^[ \t]*[(\[]\s*([a-j])\s*[)\]](?:[.:](?=\s))?[ \t]*")
_UNIT = r"(?!(?:[Kk]g|[Kk]m|[Hh]z|MW|[Kk][VvWw]A?|MVA|MPa|Volts?|Amps?|Watts?|Newtons?|Joules?|Ohms?)\b)"
_LEADS = re.compile(rf"\s*[\[(]?({_SUM})[\])]?[ \t]+(?=[\"“'‘(]*{_UNIT}[A-Z][A-Za-z]*[ ,]|\(i\)|\|)")          # '(b) 8 Discuss': the marks of part (a)
_INSIDE = re.compile(r"(?:\n[ \t]*|\n[ \t]*\|[ \t]*)(\d{1,2})[ \t]+(?=\(i\)|[A-Z][^\n|]*\|)|(?<=[:.?])[ \t]+(\d{1,2})(?=[ \t]*\n\s*(?:\(i\)|\$))")      # '8 (i) ...', '| 15 Contour value | ...' and '... on : 8 (i)': the marks of this part
_ORNAMENT = re.compile(r"\s*\n[ \t]*(?:[★☆✶*•·_=\u2014–-][ \t]*){3,}\s*\Z")                                                # * * * under the last question


def pieces(text):
    """{"": the words before the first letter, "a": ..., "b": ...}, or None when the question has no lettered parts."""
    found = []
    for m in _LETTER.finditer(text):
        if not found or ord(m[1]) == ord(found[-1][1]) + 1:
            found.append(m)
    if not found:
        return None
    ends = [m.start() for m in found[1:]] + [len(text)]
    return {"": text[:found[0].start()].strip(), **{m[1]: text[m.end():e].strip() for m, e in zip(found, ends)}}


def together(parts):
    return "\n".join(f"({k}) {t}" if k else t for k, t in parts.items() if k or t)


def marks_home(questions):
    """Marks that stand before the next part, or inside this one, go behind the words they belong to. Only on pages that print marks."""
    flat, moved = [], set()
    for q in questions:
        q["text"] = _ORNAMENT.sub("", q["text"])
        here = pieces(q["text"]) or {"": q["text"]}
        each = _EACH.search(here[""])                             # 'Write notes on the following : 10×5=50': then the 10 behind '(b) Kites 10' is no part of the words
        for k in here:
            if k and each and worth(here[k], 1) is None and (m := re.search(rf"[ \t]+(?:{each[1]}|{each[2]})\Z", here[k])):
                here[k] = here[k][:m.start()] + "\n" + m[0].strip(); moved.add(id(q))
        flat += [[q, k, t] for k, t in here.items() if k or t]
    if sum(worth(t, 1) is not None or bool(_LEADS.match(t) or _INSIDE.search(t)) for _, _, t in flat) < 2:
        return
    before = None
    for piece in flat:
        m = _LEADS.match(piece[2])
        if m and before and before[2] and worth(before[2], 1) is None:
            before[2], piece[2] = f"{before[2]}\n{m[1]}", piece[2][m.end():]
            moved |= {id(before[0]), id(piece[0])}
        m = _INSIDE.search(piece[2])
        if m and worth(piece[2], 1) is None:
            piece[2] = piece[2][:m.start(m.lastindex)] + piece[2][m.end():].lstrip(" ") + "\n" + m[m.lastindex]
            moved.add(id(piece[0]))
        before = piece
    for q in questions:
        if id(q) in moved:
            q["text"] = together({k: t for p, k, t in flat if p is q})


def _taken_apart(text):
    """{letter: (words, marks)}"""
    parts = pieces(text)
    if not parts:
        return None
    out = {}
    for k, t in parts.items():
        m = _find_marks(t, 1)
        out[k] = ((t[:m.start()] + t[m.end():]).strip(), re.sub(r"\s", "", worth(t, 1))) if m else (t, "")
    return out


def _same_letters(other, mine):
    """A look that calls part (b) 'a' is given the letters of the first reading, when the words say so."""
    out = {}
    for k, (t, m) in other.items():
        near = {j: alike(t, u) for j, (u, _) in mine.items() if u and t}
        best = max(near, key=near.get, default=k)
        j = best if near.get(best, 0) >= 0.9 and near.get(k, 0) < 0.75 else k
        out.setdefault(j, (t, m))
    return out


_DOTS = re.compile(r"(?<=\w)\.{4,}")                       # 'difficult....;': three dots and a full stop are no gap to fill in


def settle_parts(mine, others, last=True, near=()):
    """Like settle, part by part. None when the first reading or all the others show no parts. What a look did not show is no news about it."""
    mine, others = _DOTS.sub("...", mine), [_DOTS.sub("...", o) for o in others]
    first = _taken_apart(mine)
    reads = [(p, n) for p, n in zip(map(_taken_apart, others), [*near, *[False] * len(others)]) if p] if first else []
    if not reads:
        return None
    reads = [(_same_letters(p, first), n) for p, n in reads]
    result, out = Settled(mine), {}
    for k in sorted({*first, *(k for p, _ in reads for k in p)}):
        have = [(p[k], n) for p, n in reads if k in p and (p[k][0] or k)]
        words, marks = first.get(k, ("", ""))
        if not words and have:                                    # missing here: it takes two others, or the only one that there is
            (words, marks), n = have.pop(0)
            if not have and len(reads) > 1 and k:
                result.open.append(["", f"({k}) {words}"])
                continue
            result.changed = True
        elif words and not have and k:
            result.open.append([f"({k}) {words}", ""])
        if words and have:
            r = settle(words, [t for (t, _), _ in have], False, None, last, [n for _, n in have])
            result.changed, words = result.changed or r.changed, r.text
            result.open += r.open
        votes = Counter(m for m in [marks, *(m for (_, m), _ in have)] if m).most_common(2)
        if len(votes) > 1 and votes[0][1] == votes[1][1]:
            result.open.append([f"{m} marks" for m, _ in votes])
        elif votes and votes[0][0] != marks:
            marks, result.changed = votes[0][0], True
        out[k] = words + (f"\n{marks}" if marks else "")
    if result.changed:
        result.text = together(out)
    return result


def with_marks_of(text, other):
    """The first reading may leave the marks at the edge out, where the plain reading of the page has them."""
    a, b = _taken_apart(text), _taken_apart(other)
    if not a or not b or all(m or not b.get(k, ("", ""))[1] for k, (_, m) in a.items()):
        return text
    b = _same_letters(b, a)
    marks = {k: m or b.get(k, ("", ""))[1] for k, (_, m) in a.items()}
    return together({k: t + (f"\n{marks[k]}" if marks[k] else "") for k, (t, _) in a.items()})


_SHOWN = re.compile(r"(?i)\b(?:figures?|fig\.|diagrams?|shown|drawn|drawings?|sketch(?:ed)?|circuit|graph|curve|plot)\b")


def with_drawings_of(text, other):
    """'as shown in figure', and another reading of the page marks the drawing: the mark goes to the same part."""
    if "[figure]" not in other:
        return text
    a, b = _taken_apart(text), _taken_apart(other)
    if not a or not b:
        return text + "\n[figure]" if "[figure]" not in text and _SHOWN.search(text) else text
    b = _same_letters(b, a)
    new = {k for k, (t, _) in a.items() if "[figure]" in b.get(k, ("", ""))[0] and "[figure]" not in t and _SHOWN.search(t)}
    return together({k: t + ("\n[figure]" if k in new else "") + (f"\n{m}" if m else "") for k, (t, m) in a.items()}) if new else text
