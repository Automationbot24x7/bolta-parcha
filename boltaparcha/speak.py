"""From the text of a question to something that can be heard and shown.

`blocks` cuts a text into paragraphs, numbered statements, tables and drawings. `to_html` writes them for the page:
formulas as MathML for the eye and as words for the ear. `to_voice` writes the sentences for the built-in voice.
"""
from __future__ import annotations

import html
import re

from .bare import code_grid, raised_points, tidy_markup
from .maths import formula, letters

_FORMULA = re.compile(r"\$([^$]+)\$")
_LABEL = re.compile(r"^\s*((?:Statement\s*\(?\s*(?:IV|I{1,3}|V|\d)\s*\)?|Assertion\s*\(\s*A\s*\)|Reason\s*\(\s*R\s*\)|\(?(?:\d{1,2}|[IVX]{1,4}|[A-H])\)?))\s*[.):]\s+(?=\S)")
_PART = re.compile(r"^\s*(\((?:[a-h]|[ivx]{1,4})\))\s+(?=\S)")                                                                 # (b) of a question that is answered in writing, (ii) in it
_GAP = re.compile(r"_{2,}\s*(?:\((\d{1,3})\)\s*_{2,})?")
_PIECE = re.compile(r"\[\s*([PQRST])\s*\]\s*")


_ROMAN = {"I": "1", "II": "2", "III": "3", "IV": "4", "V": "5", "VI": "6"}
_R = r"(?:IV|VI|V|I{1,3})"


def roman_labels(text: str) -> bool:
    """Does this question number its statements I, II, III?"""
    return bool(re.search(rf"(?m)^\W{{0,3}}(?:Statement\W*)?{_R}\W{{0,2}}\s*[.):|]", tidy_markup(text or "")))


DRAWN, UNCHECKED = "Drawing, described by a machine.", "Nobody has checked the numbers in it."
TOGETHER = "The machine described all drawings of this question together, at the first one."


def _label_say(label):
    """'Statement (II)' is heard as 'Statement 2', '3' as '3'."""
    words = re.sub(r"[().]", " ", label).split()
    return " ".join(_ROMAN.get(w, w) for w in words)


def _part_say(label):
    """'(b)' is heard as 'Part B', '(ii)' inside it as '2'."""
    x = label.strip("() ")
    return _ROMAN.get(x.upper(), x) if set(x) <= set("ivx") else f"Part {x.upper()}"


def _romans(t):
    """'I and III only' to '1 and 3 only', only where the numbers name statements."""
    t = re.sub(rf"\b(Statements?|Lists?|Columns?|Assertion|Reason)(\s*[-(–]?\s*)({_R})\b\)?", lambda m: f"{m.group(1)} {_ROMAN[m.group(3)]}", t)
    return t


def _roman_option(t):
    if re.fullmatch(rf"\s*(?:(?:Both|Neither|Only|Either|All)\s+)?{_R}(?:\s*(?:,|and|nor|or)\s*{_R})*\s*(?:only)?\W*", t):
        return re.sub(rf"\b{_R}\b", lambda m: _ROMAN[m.group(0)], t)
    return _romans(t)


def _split_row(line):
    kept = []
    line = _FORMULA.sub(lambda m: kept.append(m.group(0)) or f"\ue000{len(kept) - 1}\ue001", line.strip())
    cells = [c.strip() for c in line.strip().strip("|").split("|")] if not line.startswith("|") or line.endswith("|") else [c.strip() for c in line.split("|")]
    return [_cell(re.sub("\ue000(\\d+)\ue001", lambda m: kept[int(m.group(1))], c)) for c in cells]


def _cell(c):
    """': Godavari' and '\u2014 Mizoram': the joining marks of a printed list are not part of the cell."""
    return re.sub(r"^\s*[:\u2014–]\s+|^\s*:(?=\w)", "", c)


def _is_row(line):
    return "|" in _FORMULA.sub(" ", line) and len(_split_row(line)) > 1


def reflow(text: str, parts=False) -> str:
    """Join lines that were only broken because the printed column ended. parts: (a), (b), (c) open a line of their own."""
    out = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            out.append("")
            continue
        prev = out[-1] if out else ""
        joinable = prev and not _is_row(prev) and not _is_row(line) and not _LABEL.match(line) and not (parts and _PART.match(line)) and "[figure]" not in line + prev
        if joinable and prev.endswith("-") and line[:1].islower() and prev[-2:-1].isalpha():
            out[-1] = prev[:-1] + line
        elif joinable and (line[:1].islower() or line[:1] in "($,;)" and not re.search(r"[.?:]$", prev)) and not re.search(r"[:?]$", prev):
            out[-1] = prev + " " + line
        else:
            out.append(line)
    return re.sub(r"\n{2,}", "\n", "\n".join(out)).strip()


def blocks(text: str, parts=False) -> list[dict]:
    """[{"type": "p", "text"} | {"type": "item", "label", "text"} | {"type": "table", "head", "rows"} | {"type": "figure"}]. A second drawing in the same question carries "again": one description speaks of both"""
    out = []
    for line in reflow(tidy_markup(text or ""), parts).split("\n"):
        if not line.strip():
            continue
        if _is_row(line):
            cells = _split_row(line)
            if out and out[-1]["type"] == "table":
                out[-1]["rows"].append(cells)
            else:
                out.append({"type": "table", "head": None, "rows": [cells]})
            continue
        pieces = re.split(r"\[figure\]", line)
        for i, p in enumerate(pieces):
            if i:
                out.append({"type": "figure", **({"again": True} if any(b["type"] == "figure" for b in out) else {})})
            if p.strip():
                m, part_ = _LABEL.match(p), parts and _PART.match(p)
                if part_:
                    out.append({"type": "item", "label": part_[1], "say": _part_say(part_[1]), "text": p[part_.end():].strip()})
                else:
                    out.append({"type": "item", "label": m.group(1).strip(), "say": _label_say(m.group(1).strip()), "text": p[m.end():].strip()} if m else {"type": "p", "text": p.strip()})
    for b in out:
        if b["type"] == "table":
            _shape(b)
    return out


def _shape(b):
    rows = [r for r in b["rows"] if any(c for c in r)]
    wide = max((len(r) for r in rows), default=0)
    rows = [r + [""] * (wide - len(r)) for r in rows]
    first = rows[0] if rows else []
    if len(rows) > 1 and not any(_LABEL.match(c + " x") or re.match(r"^\W*(\d+(\.\d+)?|[A-E]\.)(\s|$)", c) for c in first if c):
        b["head"], rows = first, rows[1:]
    b["rows"] = rows
    lists = [all(_LABEL.match(r[k] + " x") for r in rows if r[k]) and any(r[k] for r in rows) for k in range(wide)]
    if not b["head"] and wide == 2 and all(lists):
        b["head"] = ["First list", "Second list"]


def list_letters(text: str) -> list[str]:
    """The letters of the list that has to be matched: A B C D."""
    found = re.findall(r"(?:^|\n|\|)\s*\(?([A-F])[.)]\s", "\n" + tidy_markup(text or ""))
    out = []
    for l in found:
        if l == "ABCDEF"[len(out)] if len(out) < 6 else False:
            out.append(l)
    return out if len(out) >= 3 else []


def matched(option: str, letters_: list[str]):
    """'2 4 1 3' with the letters A B C D: [("A", "2"), ("B", "4"), ...], or None if this is not such an option."""
    grid = code_grid(tidy_markup(option or ""))
    if grid and letters_ and len(grid.split()) == len(letters_):
        return list(zip(letters_, grid.split()))
    return None


class Page:
    """Collects the formulas of a whole paper while its texts are turned into HTML and speech."""

    def __init__(self):
        self.formulas = {}
        self.order = []

    def _formula(self, src, both, before=""):
        f = formula(src, both, before)
        key = (src, f["say"])
        if key not in self.formulas:
            self.formulas[key] = {"id": f"f{len(self.formulas) + 1}", **f}
        return self.formulas[key]

    def runs(self, text, both=frozenset()):
        """Words, formulas and gaps of a line in order."""
        text, out, last = raised_points(text), [], 0
        for m in _FORMULA.finditer(text):
            out.append(("t", text[last:m.start()]))
            f = self._formula(m.group(1), both, text[last:m.start()][-20:])
            out.append(("f", f))
            last = m.end()
        out.append(("t", text[last:]))
        return [r for r in out if r[1]]

    def inline(self, text, both=frozenset(), used=None):
        h, runs = "", self.runs(text, both)
        for i, (kind, x) in enumerate(runs):
            if kind == "f":
                if used is not None:
                    used.append(x["id"])
                one = f'<span class="fx" data-f="{x["id"]}"><span class="see" aria-hidden="true">{x["mathml"]}</span><span class="say"> {html.escape(x["say"])} </span></span>'
                tail = re.match(r"\s?[,.;:?!)\]]+", runs[i + 1][1]) if i + 1 < len(runs) and runs[i + 1][0] == "t" else None
                if tail:                                                     # a lone question mark must not start a line
                    runs[i + 1] = ("t", runs[i + 1][1][tail.end():])
                    one = f'<span class="nb">{one}{html.escape(tail.group(), quote=False)}</span>'
                h += one
            else:
                h += _words_html(x)
        return h

    def voice(self, text, both=frozenset()):
        return _tidy_voice(" ".join(x["say"] if kind == "f" else _words_voice(x) for kind, x in self.runs(text, both)))

    # ---------------------------------------------------------------- whole texts

    def to_html(self, text, both=frozenset(), used=None, figure="", parts=False):
        out, bs = [], blocks(text, parts)
        i = 0
        while i < len(bs):
            b = bs[i]
            if b["type"] == "p":
                out.append(f"<p data-s>{self.inline(b['text'], both, used)}</p>")
            elif b["type"] == "item":
                items = []
                while i < len(bs) and bs[i]["type"] == "item":
                    items.append(f'<li data-s><span class="lab">{_heard(bs[i]["label"], bs[i]["say"])}<span class="say">:&nbsp;</span></span> <span>{self.inline(bs[i]["text"], both, used)}</span></li>')
                    i += 1
                out.append(f'<ul class="items" role="list">{"".join(items)}</ul>')
                continue
            elif b["type"] == "table":
                h = ""
                if b["head"]:
                    h = "<thead><tr>" + "".join(f'<th scope="col">{self.inline(c, both, used) or "<span class=say>Row</span>"}</th>' for c in b["head"]) + "</tr></thead>"
                rows = "".join("<tr data-s>" + "".join(f"<td>{self.inline(c, both, used)}</td>" for c in r) + "</tr>" for r in b["rows"])
                out.append(f'<div class="scroll"><table>{h}<tbody>{rows}</tbody></table></div>')
            elif b["type"] == "figure":
                about = f"<strong>Another drawing.</strong> {TOGETHER}" if b.get("again") and figure else f"<strong>{DRAWN}</strong> {UNCHECKED} {self.inline(figure, both, used)}" if figure else "<strong>Drawing.</strong> No description is available."
                out.append(f'<div class="figure" data-s>{about}</div>')
            i += 1
        return "\n".join(out)

    def to_voice(self, text, both=frozenset(), figure="", parts=False):
        """One string for each element marked data-s in to_html, in the same order."""
        out = []
        for b in blocks(text, parts):
            if b["type"] == "p":
                out.append(self.voice(b["text"], both))
            elif b["type"] == "item":
                out.append(b["say"] + ". " + self.voice(b["text"], both))
            elif b["type"] == "table":
                for r in b["rows"]:
                    cells = [self.voice(re.sub(rf"^\W?({_R})\W?(?=[.)]\s)", lambda m: _ROMAN[m.group(1)], c), both) for c in r]
                    head = [self.voice(c, both) for c in b["head"]] if b["head"] else [""] * len(r)
                    first = f"Row {cells[0].strip('. ')}. " if re.fullmatch(r"\W*\w{1,3}\W*", cells[0]) and len(cells) > 1 and not head[0] else ""
                    pairs = list(zip(head, cells))[1 if first else 0:]
                    out.append(first + _tidy_voice("; ".join((f"{h}: {c}" if h and c else c) for h, c in pairs if c)))
            else:
                out.append(f"Another drawing. {TOGETHER}" if b.get("again") and figure else f"{DRAWN} {UNCHECKED} {self.voice(figure, both)}" if figure else "Drawing. No description is available.")
        return out

    def option(self, text, both, letters_, used=None, romans=False):
        """(html, voice) of one option."""
        pairs = matched(text, letters_)
        if pairs:
            return ('<span class="pairs">' + ", ".join(f"<span>{a} <b>{b}</b></span>" for a, b in pairs) + "</span>", ", ".join(f"{a} {b}" for a, b in pairs))
        if re.fullmatch(r"\s*\[figure\]\s*(.*)", text or "", re.S):
            about = re.sub(r"\s*\[figure\]\s*", "", text)
            return f'<span class="figure">{DRAWN} {self.inline(about, both, used)}</span>', f"{DRAWN} {self.voice(about, both)}"
        flat = re.sub(r"\s*\n\s*", " ", tidy_markup(text or ""))
        if romans and _roman_option(flat) != flat:
            return _heard(flat, _roman_option(flat)), _roman_option(flat)
        return self.inline(flat, both, used), self.voice(flat, both)

    def options(self, q, both, used=None):
        """{letter: (html, voice)}. No two different options may sound the same: if they do, they are spelled out."""
        letters_, romans = list_letters(q["text"]), roman_labels(q["text"])
        out = {o: self.option(q["options"][o], both, letters_, used, romans) for o in "abcde" if (q["options"].get(o) or "").strip()}
        first = {o: v.lower() for o, (_, v) in out.items()}
        for o in first:
            for o2 in first:
                raw, raw2 = tidy_markup(q["options"][o]).strip(), tidy_markup(q["options"][o2]).strip()
                if o != o2 and first[o] == first[o2] and raw != raw2 and len(raw) <= 12 and "$" not in raw:
                    out[o] = (_heard(raw, spell(raw)), spell(raw))
        return out


def question_letters(q: dict, shared: str = "") -> frozenset:
    """Letters that stand in this question both as capital and as small letter: only these need 'capital' in front."""
    from .maths import both_cases
    texts = [shared, q.get("text", ""), *q.get("options", {}).values()]
    return both_cases([m for t in texts for m in _FORMULA.findall(tidy_markup(t or ""))])


def spell(word: str) -> str:
    """JuLY: 'capital J, small u, capital L, capital Y'."""
    return ", ".join(("capital " if c.isupper() else "small ") + c.upper() if c.isalpha() else c for c in word)


# ------------------------------------------------------------------------------------------------ words

def _heard(seen, said):
    """Shown one way, heard another way."""
    seen, said = html.escape(seen, quote=False), html.escape(said, quote=False)
    return seen if seen == said else f'<span aria-hidden="true">{seen}</span><span class="say">{said}</span>'


def _words_html(t):
    out, last = "", 0
    for m in _GAP.finditer(t):
        out += _marks(t[last:m.start()])
        out += (f'<span class="gap" aria-hidden="true">({m.group(1)})</span><span class="say"> gap {m.group(1)} </span>' if m.group(1)
                else '<span class="gap" aria-hidden="true"></span><span class="say"> blank </span>')
        last = m.end()
    return out + _marks(t[last:])


def _marks(t):
    h = re.sub(r"(?<=\S) (?=[?!:](\s|$))", "\u00a0", html.escape(t, quote=False))
    h = _PIECE.sub(lambda m: f'<b class="piece">{m.group(1)}</b> ', h)
    return re.sub(r"\[(unclear|illegible)\]", '<mark>[cannot be read]</mark>', h)


UNITS = {"cm": "centimetres", "mm": "millimetres", "km": "kilometres", "kg": "kilograms", "mg": "milligrams", "ml": "millilitres", "kN": "kilonewtons", "Hz": "hertz",
         "kHz": "kilohertz", "MHz": "megahertz", "kW": "kilowatts", "MW": "megawatts", "kV": "kilovolts", "kPa": "kilopascals", "MPa": "megapascals", "nm": "nanometres"}


def _words_voice(t):
    t = _GAP.sub(lambda m: f" gap {m.group(1)}, " if m.group(1) else ", blank, ", t)
    t = _romans(_PIECE.sub(lambda m: f". Part {m.group(1)}: ", t))
    t = re.sub(r"\[(unclear|illegible)\]", " a word that cannot be read ", t)
    t = re.sub(r"₹\s*([\d,.]+)(\s*(?:lakh|crore|thousand|million|billion))?", lambda m: f"{m.group(1).rstrip('.,')}{m.group(2) or ''} rupees" + ("" if m.group(1)[-1] not in ".," else m.group(1)[-1]), t)
    t = re.sub(r"(?<=\d)\s*[–\u2014-]\s*(?=\d)", " to ", t)
    t = re.sub(r"(?<=\d)\s?(" + "|".join(UNITS) + r")\b(?!/)", lambda m: " " + UNITS[m.group(1)], t)
    t = re.sub(r"(?<=\d)\s*°\s*C\b", " degrees Celsius", t)
    return t.replace("&", " and ").replace("\u2014", ", ").replace(" – ", ", ").replace("/", " or " if re.search(r"\b(is/are|was/were|has/have|does/do)\b", t) else "/")


def _tidy_voice(t):
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"\s+([,.;:?!])", r"\1", t)
    t = re.sub(r"([,;:])(?:\s*[,;])+", r"\1", t)
    t = re.sub(r"(^|[.?!]\s*)[,.;]\s*", r"\1", t)
    return t.strip()
