"""Checks that need no answer key: what in a reading cannot be right, and where do two readings disagree?"""
from __future__ import annotations

import collections
import difflib
import re

from .bare import bare, bare_option, code_grid, spaced, tidy_markup
from .maths import unknown_commands

OPTIONS = "abcde"
PARTS = ("before", "text", *OPTIONS)


def part(q: dict, name: str) -> str:
    return (q["options"].get(name, "") if name in OPTIONS else q.get(name, "")) or ""


def with_part(q: dict, name: str, value: str) -> dict:
    q = {**q, "options": dict(q["options"])}
    if name in OPTIONS:
        q["options"][name] = value
    else:
        q[name] = value
    return q


def same(name: str, x: str, y: str) -> bool:
    return bare_option(x) == bare_option(y) if name in OPTIONS else bare(x) == bare(y)


# ------------------------------------------------------------------------------------------------ one reading by itself

_ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6}


POINT = "a dash in it may be a decimal point"
_DASHED = re.compile(r"(?<![\w.,/$-])(\d{1,2})-(\d{1,3})(?![\w.,/-]*\d|-)")


def points_as_dashes(q):
    """1\u00b7850 kg, with a raised point, may be read as 1-850 kg. Names of the parts with 2-050, or with one number before the dash and several behind it: 1-850 kg, 1-900 kg."""
    found = [(name, m[1], m[2]) for name in PARTS for m in _DASHED.finditer(part(q, name))]
    behind = {}
    for name, a, b in found:
        if name in OPTIONS:
            behind.setdefault(a, set()).add(b)
    odd = [name for name, a, b in found if len(b) > 1 and b[0] == "0" or name in OPTIONS and len(behind[a]) > 1 and all(int(b) > int(a) for b in behind[a]) and max(map(len, behind[a])) > 1]
    return list(dict.fromkeys(odd))


def oddities(q: dict) -> list[tuple[str, str]]:
    """[(part, what is odd)] for one question. An empty list does not prove that it is right."""
    out = [(name, POINT) for name in points_as_dashes(q)]
    for name in PARTS:
        t = part(q, name)
        if re.search(r"\[unclear\]|\[illegible\]|\A\W*i don'?t know\W*\Z", t, re.I):
            out.append((name, "the model could not read a place"))
        if t.count("$") % 2:
            out.append((name, "a formula is not closed"))
        for f in re.findall(r"\$([^$]+)\$", t):
            bare_f = f.replace("\\{", "").replace("\\}", "")        # the braces of a set may close in the next formula
            if bare_f.count("{") != bare_f.count("}") or len(re.findall(r"\\left\b", f)) != len(re.findall(r"\\right\b", f)) or unknown_commands(f):
                out.append((name, "a formula is broken"))
                break
        if re.search(r"(.{12,}?)\1{3,}", t):
            out.append((name, "the model repeats itself"))
    if q.get("n") is None:
        return out
    have = [o for o in OPTIONS if q["options"].get(o, "").strip()]
    if have and len(have) < 4:
        out += [(o, "an option is missing") for o in "abcd" if o not in have]
    if not have and not q.get("written") and not re.search(r"Statement\W*\(?I\b", q["text"]):     # these have their options in the directions
        out.append(("text", "the options are missing"))
    seen = {}
    for o in have:
        b = bare_option(q["options"][o])
        if b and b in seen:
            out += [(seen[b], "two options are the same"), (o, "two options are the same")]
        seen.setdefault(b, o)
    falling = {o: m for o in have if (m := re.match(r"^\W?(\d{1,3}) ?[-–] ?(\d{2,3})\b(?!\s*[-–])", re.sub(r"[$₹]", "", q["options"][o]).strip()))}
    if len(falling) >= 3 and any(int(m.group(1)) >= int(m.group(2)) for m in falling.values()):
        out += [(o, "a decimal point was perhaps read as a dash") for o in falling]
    out += _statements(q)
    if not q["text"].strip() and not q["before"].strip() and not q.get("gap"):
        out.append(("text", "the question is empty"))
    return list(dict.fromkeys(out))


def _statements(q):
    """'1, 2 and 3' in an option needs a statement 3 in the question; 'All four' needs four."""
    text, opts = q["text"], " ; ".join(q["options"].values())
    digits = [int(m) for m in re.findall(r"(?m)^\W{0,3}(\d)\s*[.)|]", text)]
    romans = [_ROMAN[m] for m in re.findall(r"(?m)^\W{0,3}(?:Statement\W+)?(IV|VI|V|I{1,3})\b\s*[.):|]", text)]
    if digits and re.search(r"\b(only|and)\b", opts):
        named = [int(d) for d in re.findall(r"(?<![\d.])\d(?![\d.])", re.sub(r"\$[^$]*\$", " ", opts))]
        if named and max(named) > max(digits) and max(named) <= 7:
            return [("text", "a statement named in the options is missing")]
        if sorted(set(digits)) != list(range(1, max(digits) + 1)):
            return [("text", "the numbers of the statements have a gap")]
    if romans and re.search(r"\b(only|and|Both|Neither)\b", opts):
        named = [_ROMAN[r] for r in re.findall(r"\b(IV|VI|V|I{1,3})\b", opts)]
        if named and max(named) > max(romans):
            return [("text", "a statement named in the options is missing")]
    named = [o for o in q["options"].values() if re.fullmatch(r"\W*(?:Both )?[1-6](?:\s*(?:,|and|&)\s*[1-6])+(?: only)?\W*", o)]
    if len(named) > 2 and " and " in opts and not digits and not romans and not re.search(r"(?m)^\W{0,3}\d\s*[.)|]|\|", q["before"]) and not re.search(r"\b[1-4]\s*[.)]\s", text):
        return [("text", "the statements are missing")]           # "1, 2 and 3" are the options, and the question has no list
    return []


# ------------------------------------------------------------------------------------------------ against the Hindi page

_ATOM = re.compile(r"\d+(?:\.\d+)?|[A-Za-zͰ-Ͽ]|\S")
_DEVA = str.maketrans("०१२३४५६७८९", "0123456789")


class Loose(str):
    """A number in running text. Hindi puts it elsewhere in the sentence, so only its presence counts, not its place."""


def neutral(text: str) -> list[str]:
    """What stands the same on the Hindi and the English page: numbers, and everything inside formulas."""
    out = []
    for piece, is_formula in spaced((text or "").translate(_DEVA)):
        if is_formula:
            out += [a for a in _ATOM.findall(piece) if a not in "()␣,"]
        else:
            out += [Loose(a) for a in re.findall(r"\d+(?:\.\d+)?", piece)]
    return out


def parse_numbers(answer: str) -> dict[int, dict]:
    """The model's lines '31 | 1950, $x^2$ | a: 1 | b: 2 ...' to {31: {"text": .., "a": .., ...}}."""
    out = {}
    for line in tidy_markup(answer).split("\n"):
        m = re.match(r"^\W{0,4}(\d{1,3})\s*>?\s*[|.:)]\s*(.*)$", line.strip())
        if not m:
            continue
        body, q = _guard(m.group(2)), {"text": ""}
        cells = [c.strip() for c in body.split("|")]
        rest = []
        for c in cells:
            o = re.match(r"^[(\[]?([a-e])[)\]]?\s*[:.)]\s*(.*)$", c)
            if o:
                q[o.group(1)] = _unguard(o.group(2))
            else:
                rest.append(c)
        n = int(m.group(1))
        if rest and re.fullmatch(rf"\W*{n}\W*", rest[0]):
            rest = rest[1:]                                       # '15 | 15. | a: 2': the number said twice
        q["text"] = _unguard(" ; ".join(r for r in rest if r))
        if n not in out or len(str(q)) > len(str(out[n])):
            out[n] = q
    return out


def closest_row(answer: str, q: dict) -> dict | None:
    """The row for question q in the answer to a close look at the Hindi page. The cut may show neighbours too, and then
    the labels a to d come more than once: the set that contradicts q least is taken."""
    rows = parse_numbers(answer)
    if q["n"] in rows and not re.search(r"\ba\s*:.*\ba\s*:", answer, re.S):
        return rows[q["n"]]
    cells = [c.strip() for line in tidy_markup(answer).split("\n") for c in _guard(line).split("|")]
    sets, now = [], {"text": ""}
    for c in cells:
        o = re.match(r"^[(\[]?([a-e])[)\]]?\s*[:.)]\s*(.*)$", c)
        if not o:
            if "d" in now:
                sets.append(now); now = {"text": ""}
            now["text"] = (now["text"] + " ; " + _unguard(c)).strip(" ;")
            continue
        if o.group(1) in now:
            sets.append(now); now = {"text": ""}
        now[o.group(1)] = _unguard(o.group(2))
    sets = [s for s in sets + [now] if len(s) > 1 or s["text"]]
    return min(sets, key=lambda s: (len(against_twin(q, s)), -len(s)), default=None)


def _guard(s):
    return re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace("|", "\ue002"), s)


def _unguard(s):
    return s.replace("\ue002", "|").strip()


def against_twin(q: dict, twin: dict) -> list[tuple[str, str, str]]:
    """[(part, read on the English page, read on the Hindi page)] where numbers or formulas stand against each other."""
    names = [n for n in ("text", *OPTIONS) if part(q, n)]
    if not any(o in twin for o in OPTIONS):                        # no labels on the Hindi side: everything stands in one row
        return _clash([(t, n) for n in names for t in neutral(part(q, n))], neutral(twin.get("text", "")))
    out = []
    for name in names:
        if name not in twin:
            continue
        x, y = neutral(part(q, name)), neutral(twin[name])
        if name in OPTIONS:
            gx, gy = code_grid(tidy_markup(part(q, name))), code_grid(tidy_markup(twin[name]))
            if gx or gy:
                x, y = (gx or " ".join(x)).split(), (gy or " ".join(y)).split()
        out += _clash([(t, name) for t in x], y)
    return out


def _clash(x, y):
    """x: [(sign, part)], y: [sign]. Only what stands in the same place counts, and only when it is about as long:
    a row that leaves things out is a poor witness, not a contradiction."""
    out, here, there = [], collections.Counter(t for t, _ in x), collections.Counter(y)
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [t for t, _ in x], y, autojunk=False).get_opcodes():
        mine, theirs = [t for t, _ in x[i1:i2]], y[j1:j2]
        if op != "replace" or abs(len(mine) - len(theirs)) > max(1, min(len(mine), len(theirs)) // 2):
            continue
        if all(isinstance(t, Loose) for t in mine) and (not there - here or not here - there):
            continue                                              # the same numbers in another order, or some left out
        out.append((x[i1][1], " ".join(mine), " ".join(theirs)))
    return out


def confirmed_by_twin(q: dict, twin: dict, name: str) -> bool:
    """Every number and sign of this part stands on the Hindi page too, in the same order."""
    x, y = neutral(part(q, name)), neutral(twin.get(name, ""))
    return bool(x) and x == y
