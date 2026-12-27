"""Formulas: one small tree, many uses.

LaTeX comes in, the way the reading model writes it. Out of one tree come
  say(...)     the words a student hears,
  mathml(...)  the same formula for screens, braille displays and screen readers,
  steps(...)   the parts a student can walk through one by one,
  plain(...)   a bare form used to compare two readings of the same formula.

Nothing here needs the network or a formula library, and an unknown command never raises:
it is kept as a word, so a reading mistake stays visible instead of vanishing.
"""
from __future__ import annotations

import html
import re

# ---------------------------------------------------------------- symbols

GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε", "zeta": "ζ", "eta": "η",
    "theta": "θ", "vartheta": "θ", "iota": "ι", "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π",
    "varpi": "π", "rho": "ρ", "varrho": "ρ", "sigma": "σ", "varsigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ",
    "varphi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω", "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ",
    "Xi": "Ξ", "Pi": "Π", "Sigma": "Σ", "Upsilon": "Υ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
}
GREEK_NAME = {v: k.lower() for k, v in GREEK.items() if not k.startswith("var")}
CAPITAL_GREEK = set("ΓΔΘΛΞΠΣΥΦΨΩ")

OPS = {
    "times": "×", "div": "÷", "cdot": "·", "pm": "±", "mp": "∓", "ast": "*", "star": "*", "circ": "∘", "bullet": "·",
    "leq": "≤", "le": "≤", "leqslant": "≤", "geq": "≥", "ge": "≥", "geqslant": "≥", "neq": "≠", "ne": "≠", "lt": "<", "gt": ">",
    "ll": "≪", "gg": "≫", "approx": "≈", "simeq": "≈", "cong": "≅", "equiv": "≡", "sim": "∼", "propto": "∝",
    "in": "∈", "notin": "∉", "ni": "∋", "subset": "⊂", "subseteq": "⊆", "supset": "⊃", "supseteq": "⊇", "nsubseteq": "⊈",
    "cup": "∪", "cap": "∩", "setminus": "∖", "emptyset": "∅", "varnothing": "∅", "infty": "∞", "partial": "∂", "nabla": "∇",
    "forall": "∀", "exists": "∃", "neg": "¬", "lnot": "¬", "land": "∧", "wedge": "∧", "lor": "∨", "vee": "∨", "oplus": "⊕",
    "otimes": "⊗", "to": "→", "rightarrow": "→", "longrightarrow": "→", "leftarrow": "←", "leftrightarrow": "↔",
    "rightleftharpoons": "⇌", "leftrightharpoons": "⇌", "Rightarrow": "⇒", "implies": "⇒", "Leftarrow": "⇐",
    "Leftrightarrow": "⇔", "iff": "⇔", "mapsto": "↦", "uparrow": "↑", "downarrow": "↓", "angle": "∠", "measuredangle": "∠",
    "perp": "⊥", "bot": "⊥", "parallel": "∥", "nparallel": "∦", "triangle": "△", "bigtriangleup": "△", "vartriangle": "△",
    "therefore": "∴", "because": "∵", "ldots": "…", "cdots": "…", "dots": "…", "dotsc": "…", "dotsb": "…", "vdots": "…", "ddots": "…",
    "prime": "′", "degree": "°", "ell": "ℓ", "hbar": "ℏ", "Re": "ℜ", "Im": "ℑ", "mid": "|", "vert": "|", "lvert": "|", "rvert": "|",
    "Vert": "‖", "lVert": "‖", "rVert": "‖", "|": "‖", "colon": ":", "rupee": "₹", "%": "%", "&": "&", "#": "#", "$": "$", "_": "▁",
    "lbrace": "{", "rbrace": "}", "{": "{", "}": "}", "lbrack": "[", "rbrack": "]", "langle": "⟨", "rangle": "⟩",
    "lfloor": "⌊", "rfloor": "⌋", "lceil": "⌈", "rceil": "⌉", "backslash": "∖", "square": "□", "Box": "□", "blacksquare": "■",
    "checkmark": "✓", "pounds": "£", "dagger": "†", "aleph": "ℵ", "complement": "∁",
}
CHAR_OPS = {"−": "-", "–": "-", "\u2014": "-", "⩽": "≤", "⩾": "≥", "≦": "≤", "≧": "≥", "∕": "/", "⋅": "·", "•": "·", "∗": "*", "′": "′", "'": "′",
            "’": "′", "∣": "|", "‐": "-", "∆": "Δ", "µ": "μ", "ϕ": "φ", "ϵ": "ε", "º": "°", "˚": "°", "⟶": "→", "⋯": "…", "Ω": "Ω"}
SUPER = dict(zip("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ", "0123456789+-n"))
SUBSC = dict(zip("₀₁₂₃₄₅₆₇₈₉₊₋", "0123456789+-"))
VULGAR = {"½": (1, 2), "⅓": (1, 3), "⅔": (2, 3), "¼": (1, 4), "¾": (3, 4), "⅕": (1, 5), "⅖": (2, 5), "⅗": (3, 5), "⅘": (4, 5), "⅙": (1, 6),
          "⅚": (5, 6), "⅛": (1, 8), "⅜": (3, 8), "⅝": (5, 8), "⅞": (7, 8)}

FUNCS = {"sin", "cos", "tan", "cot", "sec", "csc", "cosec", "sinh", "cosh", "tanh", "coth", "arcsin", "arccos", "arctan", "log", "ln", "lg",
         "exp", "det", "dim", "ker", "gcd", "hcf", "lcm", "max", "min", "sup", "inf", "arg", "deg", "mod", "adj", "rank", "Pr", "tr"}
FUNC_SAY = {"sin": "sine", "cos": "cos", "tan": "tan", "cot": "cot", "sec": "sec", "csc": "cosec", "cosec": "cosec", "sinh": "sine h",
            "cosh": "cos h", "tanh": "tan h", "coth": "cot h", "ln": "natural log", "lg": "log", "det": "determinant of", "exp": "exponential of",
            "gcd": "g c d", "hcf": "h c f", "lcm": "l c m", "arcsin": "arc sine", "arccos": "arc cos", "arctan": "arc tan", "adj": "adjoint of",
            "max": "maximum of", "min": "minimum of", "arg": "argument of", "mod": "mod", "Pr": "probability", "tr": "trace of", "deg": "degree of"}
BIG = {"int": "∫", "iint": "∬", "iiint": "∭", "oint": "∮", "sum": "∑", "prod": "∏", "bigcup": "⋃", "bigcap": "⋂", "lim": "lim",
       "limsup": "limsup", "liminf": "liminf"}
BIG_CHARS = {"∫": "∫", "∑": "∑", "∏": "∏", "∮": "∮", "∬": "∬", "⋃": "⋃", "⋂": "⋂"}
ACCENTS = {"bar": "bar", "overline": "bar", "hat": "hat", "widehat": "hat", "vec": "vector", "overrightarrow": "vector", "dot": "dot",
           "ddot": "double dot", "tilde": "tilde", "widetilde": "tilde", "underline": "underline", "overbrace": "", "underbrace": "",
           "overleftrightarrow": "line"}
STYLE = {"mathrm", "mathbf", "mathit", "mathbb", "mathcal", "mathsf", "mathfrak", "boldsymbol", "bm", "displaystyle", "textstyle", "scriptstyle",
         "limits", "nolimits", "operatorname", "rm", "bf", "it", "mathscr", "left", "right", "bigl", "bigr", "Bigl", "Bigr", "big", "Big",
         "bigg", "Bigg", "biggl", "biggr", "Biggl", "Biggr", "cal", "scriptscriptstyle", "mathstrut", "strut", "phantom", "nonumber", "hline",
         "middle", "boxed", "cancel"}
TEXTY = {"text", "textrm", "textbf", "textit", "mbox", "texttt", "textsf", "hbox", "textnormal", "emph"}
SPACES = {",", ";", "!", ":", " ", "quad", "qquad", ">", "enspace", "thinspace", "hspace", "vspace", "hfill", "displaylimits", "\\"}
MATRICES = {"matrix": "", "pmatrix": "(", "bmatrix": "[", "Bmatrix": "{", "vmatrix": "|", "Vmatrix": "‖", "smallmatrix": "", "array": "",
            "aligned": "", "align": "", "align*": "", "gathered": "", "split": "", "gather": "", "gather*": "", "cases": "cases",
            "tabular": "", "equation": "", "equation*": "", "eqnarray": ""}
CLOSE = {"(": ")", "[": "]", "{": "}", "|": "|", "‖": "‖", "⟨": "⟩", "⌊": "⌋", "⌈": "⌉"}

ELEMENTS = set("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd "
               "Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac "
               "Th Pa U Np Pu Am".split())


class Node:
    """A piece of a formula: a kind, a value and children."""
    __slots__ = ("k", "v", "c", "i")

    def __init__(self, k, v=None, c=None):
        self.k, self.v, self.c, self.i = k, v, c or [], []      # i: numbers of the walk-through steps this piece belongs to

    def __repr__(self):
        return f"{self.k}({self.v!r}{', ' + repr(self.c) if self.c else ''})"


def row(items):
    items = [i for i in items if i is not None]
    return items[0] if len(items) == 1 else Node("row", None, items)


# ---------------------------------------------------------------- reading LaTeX

_TOKEN = re.compile(r"""
    \\(?P<env>begin|end)\s*\{\s*(?P<name>[a-zA-Z]+\*?)\s*\}
  | \\(?P<cmd>[a-zA-Z]+|.)
  | (?P<num>\d{1,3}(?:,\d{2,3})*,\d{3}(?![\d])(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)
  | (?P<space>\s+)
  | (?P<ch>.)
""", re.X | re.S)


def _tokens(src: str):
    out = []
    for m in _TOKEN.finditer(src):
        g = m.lastgroup
        if m.group("env"):
            out.append((m.group("env"), m.group("name"), m.start()))
        elif m.group("cmd") is not None:
            out.append(("cmd", m.group("cmd"), m.start()))
        elif m.group("num") is not None:
            n = m.group("num")
            before = src[: m.start()].rstrip()[-1:]
            after = src[m.end():].lstrip()[:1]
            if "," in n and before in "([{," and before and after in ")]},":
                # (4,100) is a point, 4,100 on its own is a number
                parts = n.split(",")
                for i, p in enumerate(parts):
                    if i:
                        out.append(("ch", ",", m.start()))
                    out.append(("num", p, m.start()))
            else:
                out.append(("num", n.replace(",", ""), m.start()))
        elif g == "space":
            out.append(("space", " ", m.start()))
        else:
            out.append(("ch", m.group("ch"), m.start()))
    return out


class _Reader:
    def __init__(self, src):
        self.src = src
        self.t = _tokens(src)
        self.i = 0

    def skip(self):
        while self.i < len(self.t) and self.t[self.i][0] == "space":
            self.i += 1

    def peek(self):
        self.skip()
        return self.t[self.i][:2] if self.i < len(self.t) else (None, None)

    def next(self):
        self.skip()
        tok = self.t[self.i][:2] if self.i < len(self.t) else (None, None)
        self.i += 1
        return tok

    # a whole run of things up to a stop mark
    def run(self, stop):
        items = []
        while True:
            tok = self.peek()
            if tok[0] is None or stop(tok):
                return items
            before = self.i
            node = self.scripted()
            if node is not None:
                items.append(node)
            if self.i == before:           # never stand still
                self.i += 1

    def group(self):
        """One argument: a braced group or a single atom."""
        if self.peek() == ("ch", "{"):
            self.next()
            items = self.run(lambda t: t == ("ch", "}"))
            self.next()
            return Node("row", None, items) if len(items) != 1 else items[0]
        a = self.atom()
        return a if a is not None else Node("row")

    def raw_group(self):
        """The untouched text of a braced group."""
        if self.peek() != ("ch", "{"):
            t = self.next()
            return t[1] or ""
        self.next()
        start = self.t[self.i][2] if self.i < len(self.t) else len(self.src)
        depth = 1
        while self.i < len(self.t):
            kind, val, pos = self.t[self.i]
            self.i += 1
            if (kind, val) == ("ch", "{"):
                depth += 1
            elif (kind, val) == ("ch", "}"):
                depth -= 1
                if depth == 0:
                    return self.src[start:pos]
        return self.src[start:]

    def scripted(self):
        base = self.atom()
        sub = sup = None
        while True:
            tok = self.peek()
            if tok == ("ch", "_"):
                self.next()
                s = self.group()
                sub = s if sub is None else row([sub, s])
            elif tok == ("ch", "^"):
                self.next()
                s = self.group()
                sup = s if sup is None else row([sup, s])
            elif tok[0] == "ch" and tok[1] in "'′’" and base is not None:
                self.next()
                p = Node("op", "′")
                sup = p if sup is None else row([sup, p])
            elif tok[0] == "ch" and tok[1] in SUPER:
                s = ""
                while self.peek()[0] == "ch" and self.peek()[1] in SUPER:
                    s += SUPER[self.next()[1]]
                sup = parse(s) if sup is None else row([sup, parse(s)])
            elif tok[0] == "ch" and tok[1] in SUBSC:
                s = ""
                while self.peek()[0] == "ch" and self.peek()[1] in SUBSC:
                    s += SUBSC[self.next()[1]]
                sub = parse(s) if sub is None else row([sub, parse(s)])
            elif tok[0] == "cmd" and tok[1] in ("limits", "nolimits", "displaylimits"):
                self.next()
            else:
                break
        if sub is None and sup is None:
            return base
        if base is None:
            base = Node("row")
        if base.k == "big":
            return Node("big", base.v, [sub or Node("row"), sup or Node("row")])
        if sup is None:
            return Node("sub", None, [base, sub])
        if sub is None:
            return Node("sup", None, [base, sup])
        return Node("subsup", None, [base, sub, sup])

    def atom(self):
        kind, val = self.next()
        if kind is None:
            return None
        if kind == "num":
            return Node("num", val)
        if kind == "begin":
            return self.matrix(val)
        if kind == "end":
            return None
        if kind == "ch":
            if val == "{":
                items = self.run(lambda t: t == ("ch", "}"))
                self.next()
                return Node("row", None, items) if len(items) != 1 else items[0]
            if val in "}&":
                return None
            if val == "~":
                return None
            if val in "^_":                 # a script with nothing before it, as in ^nC_r
                self.i -= 1
                return Node("row")
            return self.char(val)
        return self.command(val)

    def char(self, ch):
        ch = CHAR_OPS.get(ch, ch)
        if ch in VULGAR:
            a, b = VULGAR[ch]
            return Node("frac", None, [Node("num", str(a)), Node("num", str(b))])
        if ch == "√":
            return Node("sqrt", None, [self.group()])
        if ch in BIG_CHARS:
            return Node("big", ch, [Node("row"), Node("row")])
        if ch in GREEK_NAME or ch in CAPITAL_GREEK:
            return Node("var", ch)
        if ch.isalpha():
            return Node("var", ch)
        return Node("op", ch)

    def command(self, c):
        if c in GREEK:
            return Node("var", GREEK[c])
        if c in ("frac", "dfrac", "tfrac", "cfrac"):
            return Node("frac", None, [self.group(), self.group()])
        if c in ("binom", "dbinom", "tbinom"):
            return Node("binom", None, [self.group(), self.group()])
        if c == "sqrt":
            idx = None
            if self.peek() == ("ch", "["):
                self.next()
                idx = row(self.run(lambda t: t == ("ch", "]")))
                self.next()
            x = self.group()
            return Node("sqrt", None, [x] if idx is None else [x, idx])
        if c in ("left", "middle", "right") or c.lower() in ("bigl", "bigr", "biggl", "biggr", "big", "bigg"):
            if c == "left":
                return self.fence()
            return self.delimiter()
        if c in ACCENTS:
            return Node("acc", ACCENTS[c], [self.group()])
        if c in TEXTY:
            return _text(self.raw_group())
        if c in ("mathrm", "operatorname", "rm"):
            raw = self.raw_group() if self.peek() == ("ch", "{") else ""
            word = raw.replace("~", " ").strip()
            if re.fullmatch(r"[A-Za-z]{2,}", word):
                if word in FUNCS:
                    return Node("fn", word)
                if _elements(word):
                    return row([Node("var", ch) for ch in word]) if len(word) > 1 else Node("var", word)
                return Node("word", word)
            return parse(raw) if raw else None
        if c == "ce":
            return parse(_chem(self.raw_group()))
        if c in ("overset", "stackrel"):
            over, base = self.group(), self.group()
            return Node("over", None, [base, over])
        if c == "underset":
            under, base = self.group(), self.group()
            return Node("under", None, [base, under])
        if c in ("xrightarrow", "xlongrightarrow"):
            under = None
            if self.peek() == ("ch", "["):
                self.next()
                under = row(self.run(lambda t: t == ("ch", "]")))
                self.next()
            over = self.group()
            node = Node("over", None, [Node("op", "→"), over])
            return node if under is None else Node("under", None, [node, under])
        if c in ("not",):
            nxt = self.atom()
            neg = {"=": "≠", "∈": "∉", "⊂": "⊄", "⊆": "⊈", "≡": "≢", "|": "∤", "∥": "∦"}
            if nxt is not None and nxt.k == "op" and nxt.v in neg:
                return Node("op", neg[nxt.v])
            return nxt
        if c in BIG:
            return Node("big", BIG[c], [Node("row"), Node("row")])
        if c in FUNCS:
            return Node("fn", c)
        if c == "pmod":
            return row([Node("op", "("), Node("fn", "mod"), self.group(), Node("op", ")")])
        if c == "bmod":
            return Node("fn", "mod")
        if c in ("tag", "label"):
            self.raw_group()
            return None
        if c in ("color", "textcolor"):
            self.raw_group()
            return None
        if c in ("hspace", "vspace"):
            self.raw_group()
            return None
        if c in STYLE:
            return self.group() if self.peek() == ("ch", "{") else None
        if c in SPACES:
            return None
        if c in OPS:
            return Node("op", OPS[c])
        return Node("unknown", c)

    def delimiter(self):
        kind, val = self.next()
        if kind == "cmd":
            return Node("op", OPS.get(val, val)) if val != "." else None
        if val == ".":
            return None
        return Node("op", CHAR_OPS.get(val, val)) if val else None

    def fence(self):
        o = self.delimiter()
        items = self.run(lambda t: t == ("cmd", "right"))
        self.next()
        c = self.delimiter() if self.i <= len(self.t) else None
        return Node("fence", (o.v if o else "", c.v if c else ""), [Node("row", None, items)])

    def matrix(self, name):
        if name in ("array", "tabular") and self.peek() == ("ch", "{"):
            self.raw_group()
        rows, line, cell = [], [], []

        def end_cell():
            line.append(row(cell[:]) if cell else Node("row"))
            cell.clear()

        while True:
            tok = self.peek()
            if tok[0] is None or tok == ("end", name) or tok[0] == "end":
                self.next()
                break
            if tok == ("ch", "&"):
                self.next(); end_cell()
            elif tok in (("cmd", "\\"), ("cmd", "cr"), ("cmd", "newline")):
                self.next(); end_cell(); rows.append(line[:]); line.clear()
            elif tok == ("cmd", "hline"):
                self.next()
            else:
                before = self.i
                n = self.scripted()
                if n is not None:
                    cell.append(n)
                if self.i == before:
                    self.i += 1
        if cell or line:
            end_cell(); rows.append(line[:])
        rows = [r for r in rows if any(x.k != "row" or x.c for x in r)]
        if name not in MATRICES or MATRICES[name] == "" and all(len(r) == 1 for r in rows) and name not in ("matrix", "smallmatrix", "array"):
            return Node("lines", None, [row(r) for r in rows]) if len(rows) > 1 else row([x for r in rows for x in r])
        if name in ("aligned", "align", "align*", "split", "eqnarray"):
            return Node("lines", None, [row(r) for r in rows])
        return Node("cases" if name == "cases" else "matrix", MATRICES[name], [Node("row", None, r) for r in rows])


def _text(raw):
    raw = raw.replace("~", " ").replace("\\ ", " ").replace("\\,", " ")
    if "$" in raw:
        parts = []
        for i, seg in enumerate(raw.split("$")):
            parts.append(parse(seg) if i % 2 else Node("text", seg))
        return row([p for p in parts if p.k != "text" or p.v.strip()])
    return Node("text", raw) if raw.strip() else None


def _chem(raw):
    """The common part of the chemistry notation \\ce{...}: digits after a letter or bracket are lowered."""
    s = raw.replace("->", r"\rightarrow ").replace("<=>", r"\rightleftharpoons ")
    s = re.sub(r"(?<=[A-Za-z)\]])(\d+)", r"_{\1}", s)
    s = re.sub(r"\^\{?(\d*[+-])\}?", r"^{\1}", s)
    return re.sub(r"(?<=[A-Za-z}\)])([+-])(?=\s|$)", r"^{\1}", s)


def _elements(word):
    """Element symbols that spell this word, or None."""
    m = re.fullmatch(r"(?:[A-Z][a-z]?)+", word)
    if not m:
        return None
    parts = re.findall(r"[A-Z][a-z]?", word)
    return parts if all(p in ELEMENTS for p in parts) else None


def parse(src: str) -> Node:
    """LaTeX to tree. Brackets are paired, and a simple a/b becomes a fraction. A capital sigma that runs from i = 1 to n is a sum."""
    r = _Reader(re.sub(r"(?:\\Sigma(?![a-zA-Z])|Σ)(?=\s*(?:\\limits\s*)?_\s*\{[^{}]*=)", r"\\sum ", src))
    items = []
    while r.peek()[0] is not None:
        before = r.i
        n = r.scripted()
        if n is not None:
            items.append(n)
        if r.i == before:
            r.i += 1
    return _tidy(Node("row", None, items))


def _tidy(n: Node) -> Node:
    if n.k in ("matrix", "cases"):          # the rows of a table keep their cells apart: -1 is one cell, not two
        for r in n.c:
            r.c = [_tidy(x) for x in r.c]
        return n
    n.c = [_tidy(x) for x in n.c]
    if n.k != "row":
        return n
    flat = []
    for x in n.c:                           # unpack plain groups, keep empty bases of prescripts
        flat.extend(x.c if x.k == "row" and x.c else [x])
    flat = [x for i, x in enumerate(flat) if not (x.k == "row" and not x.c)]
    flat = _prescripts(flat)
    flat = _brackets(flat)
    n.c = flat
    return n.c[0] if len(n.c) == 1 else n


def _prescripts(items):
    """^nC_r is written as an empty base with a power, then C with an index: join them into one symbol."""
    out, i = [], 0
    while i < len(items):
        x = items[i]
        if (x.k == "sup" and x.c[0].k == "row" and not x.c[0].c and i + 1 < len(items)
                and items[i + 1].k == "sub" and items[i + 1].c[0].k == "var" and items[i + 1].c[0].v in "CP"):
            out.append(Node("choose", items[i + 1].c[0].v, [x.c[1], items[i + 1].c[1]]))
            i += 2
            continue
        out.append(x)
        i += 1
    return out


def _brackets(items):
    """Pair up ordinary brackets so that a power belongs to the whole bracket."""
    if (len(items) > 3 and all(x.k == "op" and x.v == v for x, v in ((items[0], "<"), (items[-1], ">")))
            and any(x.k == "op" and x.v == "," for x in items)):
        items = [Node("fence", ("⟨", "⟩"), [row(items[1:-1])])]
    stack = [[None, []]]
    for x in items:
        base = x.c[0] if x.k in ("sup", "sub", "subsup") and x.c else x
        if x.k == "op" and x.v in ("(", "[", "{", "⟨", "⌊", "⌈"):
            stack.append([x.v, []])
        elif base.k == "op" and base.v in (")", "]", "}", "⟩", "⌋", "⌉") and len(stack) > 1:
            o, inner = stack.pop()
            f = Node("fence", (o, base.v), [row(inner)])
            if x is not base:
                f = Node(x.k, x.v, [f] + x.c[1:])
            stack[-1][1].append(f)
        else:
            stack[-1][1].append(x)
    while len(stack) > 1:                    # a bracket that never closes stays an ordinary sign
        o, inner = stack.pop()
        stack[-1][1].extend([Node("op", o)] + inner)
    return _bars(stack[0][1])


def _bars(items):
    """Pair up | ... | into a modulus when the bars come in twos and no colon-style bar is likely."""
    at = [i for i, x in enumerate(items) if (x.k == "op" and x.v == "|") or (x.k in ("sup", "sub", "subsup") and x.c[0].k == "op" and x.c[0].v == "|")]
    if len(at) < 2 or len(at) % 2:
        return items
    out, i = [], 0
    pairs = {at[j]: at[j + 1] for j in range(0, len(at), 2)}
    while i < len(items):
        if i in pairs:
            j = pairs[i]
            f = Node("fence", ("|", "|"), [row(items[i + 1:j])])
            end = items[j]
            out.append(f if end.k == "op" else Node(end.k, end.v, [f] + end.c[1:]))
            i = j + 1
        else:
            out.append(items[i]); i += 1
    return out


# ---------------------------------------------------------------- the words a student hears

OP_SAY = {
    "+": "plus", "-": "minus", "×": "times", "÷": "divided by", "·": "dot", "±": "plus or minus", "∓": "minus or plus", "*": "star",
    "=": "equals", "≠": "is not equal to", "<": "is less than", ">": "is greater than", "≤": "is less than or equal to",
    "≥": "is greater than or equal to", "≪": "is much less than", "≫": "is much greater than", "≈": "is approximately equal to",
    "≅": "is congruent to", "≡": "is equivalent to", "≢": "is not equivalent to", "∼": "is similar to", "∝": "is proportional to",
    "∈": "belongs to", "∉": "does not belong to", "∋": "contains", "⊂": "is a subset of", "⊆": "is a subset of or equal to",
    "⊄": "is not a subset of", "⊈": "is not a subset of or equal to", "⊃": "is a superset of", "⊇": "is a superset of or equal to",
    "∪": "union", "∩": "intersection", "∖": "set minus", "∅": "the empty set", "∞": "infinity", "∂": "partial", "∇": "del",
    "∀": "for all", "∃": "there exists", "¬": "not", "∧": "and", "∨": "or", "⊕": "circle plus", "⊗": "circle times", "→": "arrow",
    "←": "left arrow", "↔": "double arrow", "⇌": "in equilibrium with", "⇒": "implies", "⇐": "is implied by", "⇔": "if and only if",
    "↦": "maps to", "↑": "up arrow", "↓": "down arrow", "∠": "angle", "⊥": "is perpendicular to", "∥": "is parallel to",
    "∦": "is not parallel to", "△": "triangle", "∴": "therefore", "∵": "because", "…": "dot dot dot", "′": "prime", "°": "degrees",
    "ℓ": "l", "ℏ": "h bar", "ℜ": "real part of", "ℑ": "imaginary part of", "|": "vertical bar", "‖": "double bar", ":": "is to",
    "/": "over", "%": "percent", "!": "factorial", "₹": "rupees", ",": ",", ";": ";", ".": "", "?": "", "∘": "circle", "▁": "blank",
    "□": "box", "■": "filled box", "&": "and", "$": "dollars", "£": "pounds", "∤": "does not divide",
}
FENCE_SAY = {"(": ("open bracket", "close bracket"), "[": ("open square bracket", "close square bracket"),
             "{": ("open curly bracket", "close curly bracket"), "⟨": ("open angle bracket", "close angle bracket"),
             "⌊": ("floor of", "end floor"), "⌈": ("ceiling of", "end ceiling")}
ROOTS = {"3": "cube root of", "4": "fourth root of", "5": "fifth root of", "6": "sixth root of", "7": "seventh root of", "8": "eighth root of",
         "n": "n th root of"}
NUMBER_WORD = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
RELATIONS = set("=≠<>≤≥≈≅≡∼∝∈∉⊂⊆⊃⊇→⇌⇒⇔≪≫")


def _simple(n):
    """One thing that needs no spoken end mark."""
    if n.k in ("num", "var", "word", "text", "fn"):
        return True
    if n.k == "op":
        return n.v in "∞∅"
    if n.k == "sub":
        return _simple(n.c[0]) and _simple(n.c[1])
    if n.k == "row" and len(n.c) == 2 and n.c[0].k == "num" and n.c[1].k == "var":
        return True                          # 2x
    return False


def _short(n):
    """Clear on its own above or below a fraction bar: 2x, x squared, dy, d squared y."""
    if _simple(n):
        return True
    if n.k == "sup":
        return _simple(n.c[0]) and plain(n.c[1]) in ("2", "3")
    return re.fullmatch(r"d(\^2)?[a-zA-Z]?(\^2)?", plain(n)) is not None


class _Voice:
    def __init__(self, both_cases=frozenset(), chem=False):
        self.both = both_cases               # letters that appear as capital and small in the same question
        self.depth = 0
        self.chem = chem
        self.inside = ""                     # the bracket we are in: a colon in { } means "such that"

    def letter(self, ch):
        if ch in GREEK_NAME:
            return ("capital " if ch in CAPITAL_GREEK else "") + GREEK_NAME[ch]
        if ch.lower() in self.both and ch.isalpha():
            return ("capital " if ch.isupper() else "small ") + ch.upper()
        return "A" if ch == "a" else ch      # a lone "a" is read as the article, "A" as the letter

    def many(self, items):
        out, i, chained = [], 0, False
        while i < len(items):
            x = items[i]
            nxt = items[i + 1] if i + 1 < len(items) else None
            prev = items[i - 1] if i else None
            if x.k == "op" and x.v in ",;":
                chained = False
            if x.k == "op" and OP_SAY.get(x.v, "").startswith("is ") and x.v not in ":":
                # 0 < x < 5 is heard as "0 is less than x, which is less than 5"
                out.append((", which " if chained else "") + OP_SAY[x.v]); chained = True; i += 1; continue
            if x.k == "num" and nxt is not None and nxt.k == "frac" and all(y.k == "num" for y in nxt.c):
                out.append(f"{x.v} and {self.say(nxt)}"); i += 2; continue
            # triangle ABC, angle ABC
            if x.k == "var" and x.v == "Δ" and _caps(items, i + 1) >= 3:
                out.append("triangle"); i += 1; continue
            # f(x), P(A)
            if x.k == "var" and nxt is not None and nxt.k == "fence" and nxt.v[0] == "(" and _is_function(x, nxt.c[0]):
                inner = nxt.c[0]
                if len(self.args(inner)) == 1 and _simple(inner):
                    out.append(f"{self.letter(x.v)} of {self.say(inner)}")
                else:
                    out.append(f"{self.letter(x.v)} of, {self.say(nxt)}")
                i += 2; continue
            if x.k == "op" and x.v == "-" and (prev is None or (prev.k == "op" and prev.v not in "!%°∞′…")):
                out.append("minus"); i += 1; continue
            if x.k == "op" and x.v == "→" and prev is not None and nxt is not None and not self.chem and _simple(prev) and _simple(nxt):
                out.append("tends to"); i += 1; continue
            if x.k == "op" and x.v == "→":
                out.append("gives" if self.chem else "arrow"); i += 1; continue
            if x.k == "op" and x.v == ":" and self.inside == "{":
                out.append("such that"); i += 1; continue
            if x.k == "op" and x.v == "|" and prev is not None and nxt is not None:
                out.append("such that" if self.inside == "{" else "given"); i += 1; continue
            if x.k == "op" and x.v == "/" and nxt is not None:
                out.append("over"); i += 1; continue
            if x.k == "op" and x.v == "′" and prev is not None:
                out.append("prime"); i += 1; continue
            out.append(self.say(x))
            i += 1
        return _join(out)

    def args(self, n):
        items = n.c if n.k == "row" else [n]
        groups, cur = [], []
        for x in items:
            if x.k == "op" and x.v == ",":
                groups.append(cur); cur = []
            else:
                cur.append(x)
        return groups + [cur]

    def say(self, n):
        k = n.k
        if k == "row":
            return self.many(n.c)
        if k == "num":
            return n.v
        if k == "var":
            return self.letter(n.v)
        if k == "word":
            return UNIT_SAY.get(n.v, n.v)
        if k == "text":
            return n.v.strip()
        if k == "unknown":
            return n.v
        if k == "fn":
            return FUNC_SAY.get(n.v, n.v)
        if k == "op":
            return OP_SAY.get(n.v, n.v)
        if k == "frac":
            return self.fraction(n)
        if k == "binom":
            return f"{self.wrap(n.c[0])} choose {self.wrap(n.c[1])}"
        if k == "choose":
            return f"{self.wrap(n.c[0])} {n.v} {self.wrap(n.c[1])}"
        if k == "sqrt":
            return self.root(n)
        if k in ("sup", "sub", "subsup"):
            return self.scripts(n)
        if k == "acc":
            inner = self.say(n.c[0])
            if n.v in ("", "underline"):
                return inner
            if _simple(n.c[0]) or (n.c[0].k == "row" and all(x.k == "var" for x in n.c[0].c)):
                return f"vector {inner}" if n.v == "vector" else f"line {inner}" if n.v == "line" else f"{inner} {n.v}"
            return f"{n.v} over, {inner}, end {n.v}"
        if k == "over":
            if n.c[0].k == "op" and n.c[0].v == "→":
                return f"{'gives' if self.chem else 'arrow'}, with {self.say(n.c[1])} over the arrow,"
            return f"{self.say(n.c[0])} with {self.say(n.c[1])} above"
        if k == "under":
            return f"{self.say(n.c[0])} with {self.say(n.c[1])} below"
        if k == "big":
            return self.big(n)
        if k == "fence":
            return self.fence(n)
        if k == "matrix":
            return self.table(n)
        if k == "cases":
            parts = [f"case {i + 1}: {', '.join(self.say(x) for x in r.c)}" for i, r in enumerate(n.c)]
            return f"{len(n.c)} cases, {'; '.join(parts)}, end cases"
        if k == "lines":
            return "; ".join(self.say(x) for x in n.c)
        return ""

    def wrap(self, n):
        return self.say(n) if _simple(n) else f"open bracket, {self.say(n)}, close bracket"

    def fraction(self, n):
        a, b = n.c
        if _short(a) and _short(b):
            return f"{self.say(a)} over {self.say(b)}"
        self.depth += 1
        name = "fraction" if self.depth == 1 else "inner fraction" if self.depth == 2 else f"level {self.depth} fraction"
        text = f"{name}, {self.say(a)}, over, {self.say(b)}, end {name}"
        self.depth -= 1
        return text

    def root(self, n):
        x = n.c[0]
        if len(n.c) == 2:
            idx = plain(n.c[1])
            start = ROOTS.get(idx, f"root of order {self.say(n.c[1])} of")
        else:
            start = "root" if _simple(x) else "square root of"
        return f"{start} {self.say(x)}" if _simple(x) else f"{start}, {self.say(x)}, end root"

    def scripts(self, n):
        base = n.c[0]
        sub = n.c[1] if n.k in ("sub", "subsup") else None
        sup = n.c[2] if n.k == "subsup" else n.c[1] if n.k == "sup" else None
        head = self.say(base)
        if base.k == "fence" and base.v[0] not in "|‖":
            head += ","
        if sub is not None:
            if base.k == "fn" and base.v in ("log", "lg"):
                head = f"log to the base {self.say(sub)}"
                if sup is None:
                    return head + ("," if not _simple(sub) else "") + " of"
            elif self.chem and sub.k == "num":
                head += f" {sub.v}"
            elif _simple(sub):
                head += f" sub {self.say(sub)}"
            else:
                head += f" sub, {self.say(sub)}, end sub"
        if sup is None:
            return head
        p = plain(sup)
        if p == "°" or (sup.k == "op" and sup.v == "∘"):
            return f"{head} degrees"
        if p and set(p) <= {"′"}:
            return head + {1: " prime", 2: " double prime", 3: " triple prime"}.get(len(p), " prime" * len(p))
        if re.fullmatch(r"\d*[+-]", p) and (self.chem or base.k == "row" and not base.c):
            return f"{head} {p[:-1] + ' ' if p[:-1] else ''}{'plus' if p[-1] == '+' else 'minus'}"
        if p in ("+", "-"):
            return f"{head} {'plus' if p == '+' else 'minus'}"
        if p == "-1" and base.k == "fn":
            return f"{head} inverse"
        if p == "T" and base.k in ("var", "fence", "acc") and (base.k != "var" or base.v.isupper()):
            return f"{head} transpose"
        if p == "2":
            return f"{head} squared"
        if p == "3":
            return f"{head} cubed"
        if _simple(sup) or p == "-1" or re.fullmatch(r"-?\d+(\.\d+)?|-[a-zA-Z]", p):
            return f"{head} to the power {self.say(sup)}"
        return f"{head} to the power, {self.say(sup)}, end power"

    def big(self, n):
        lo, hi = n.c
        has_lo, has_hi = bool(plain(lo)), bool(plain(hi))
        if n.v in ("lim", "limsup", "liminf"):
            return f"limit as {self.say(lo)}, of" if has_lo else "limit of"
        name = {"∫": "integral", "∬": "double integral", "∭": "triple integral", "∮": "closed integral", "∑": "sum", "∏": "product",
                "⋃": "union", "⋂": "intersection"}[n.v]
        if has_lo and has_hi:
            return f"{name} from {self.say(lo)} to {self.say(hi)}, of"
        if has_lo:
            return f"{name} over {self.say(lo)}, of"
        return f"{name} of"

    def fence(self, n):
        o, c = n.v
        inner = n.c[0]
        if inner.k == "matrix" and not inner.v:
            return self.table(Node("matrix", o, inner.c))
        was, self.inside = self.inside, o
        body = self.say(inner)
        self.inside = was
        if o == "|" and c == "|":
            return f"modulus of {body}" if _simple(inner) else f"modulus of, {body}, end modulus"
        if o == "‖":
            return f"norm of, {body}, end norm"
        if not o and c == "|":
            return f"{body}, evaluated"
        if not o or not c:
            return body
        a = FENCE_SAY.get(o, ("open bracket", "close bracket"))[0]
        b = FENCE_SAY.get({v: k for k, v in CLOSE.items()}.get(c, "("), ("open bracket", "close bracket"))[1]
        return f"{a}, {body}, {b}"

    def table(self, n):
        rows = n.c
        cols = max((len(r.c) if r.k == "row" else 1) for r in rows) if rows else 0
        name = "determinant" if n.v == "|" else "matrix"
        if cols == 1 and len(rows) > 1 and name == "matrix":
            return f"column of {len(rows)}: " + ", ".join(self.say(r) for r in rows) + ", end column"
        parts = [f"row {i + 1}: " + ", ".join(self.say(x) for x in (r.c if r.k == "row" else [r])) for i, r in enumerate(rows)]
        return f"{name}, {len(rows)} by {cols}, " + "; ".join(parts) + f"; end {name}"


def _is_function(name, inside):
    """f(x), C(s), P(A): a letter in front of a bracket that names a function, not a product."""
    if name.v in "fghFGHPQφψ":
        return True
    return inside.k == "var" and inside.v in "stxynzkθω" and inside.v != name.v


def _caps(items, i):
    n = 0
    while i + n < len(items) and items[i + n].k == "var" and items[i + n].v.isupper():
        n += 1
    return n


def _join(parts):
    s = " ".join(p for p in parts if p)
    s = re.sub(r"\s+([,;])", r"\1", s)
    s = re.sub(r"\b(end (?:inner |level \d )?(?:fraction|power|root|modulus|sub|matrix|determinant|cases|column|norm|floor|ceiling|bar|hat)"
               r"|close (?:square |curly |angle )?bracket)(?= [A-Za-z0-9])", r"\1,", s)
    s = re.sub(r",(\s*,)+", ",", s)
    return re.sub(r"\s{2,}", " ", s).strip(" ")


UNIT_SAY = {
    "cm": "centimetres", "mm": "millimetres", "km": "kilometres", "kg": "kilograms", "mg": "milligrams", "ml": "millilitres", "mL": "millilitres",
    "Hz": "hertz", "kHz": "kilohertz", "MHz": "megahertz", "kW": "kilowatts", "MW": "megawatts", "kJ": "kilojoules", "Pa": "pascals", "kPa": "kilopascals",
    "MPa": "megapascals", "kN": "kilonewtons", "mol": "mole", "rad": "radians", "sq": "square", "gm": "grams", "hr": "hours", "min": "minutes",
}

# a measure written as one formula, such as m/s^2: read as units, not as a fraction of letters
UNITS = {
    "m/s": "metres per second", "m/s^2": "metres per second squared", "ms^(-1)": "metres per second", "ms^(-2)": "metres per second squared",
    "m^2": "square metres", "m^3": "cubic metres", "cm^2": "square centimetres", "cm^3": "cubic centimetres", "mm^2": "square millimetres",
    "mm^3": "cubic millimetres", "km^2": "square kilometres", "km/h": "kilometres per hour", "km/hr": "kilometres per hour",
    "kg/m^3": "kilograms per cubic metre", "g/cm^3": "grams per cubic centimetre", "N/m^2": "newtons per square metre", "N/mm^2": "newtons per square millimetre",
    "kN/m^2": "kilonewtons per square metre", "W/m^2": "watts per square metre", "kgm^(-3)": "kilograms per cubic metre", "l/s": "litres per second",
    "molL^(-1)": "moles per litre", "mol^(-1)": "per mole", "cm^(-1)": "per centimetre", "m^(-1)": "per metre", "s^(-1)": "per second",
    "kN/m": "kilonewtons per metre", "kJ/kg": "kilojoules per kilogram", "J/kg": "joules per kilogram", "kg/m^2": "kilograms per square metre",
    "m^3/s": "cubic metres per second", "°C": "degrees Celsius", "°F": "degrees Fahrenheit", "A/m^2": "amperes per square metre", "ft^2": "square feet",
    "V/m": "volts per metre", "N/m": "newtons per metre", "N/C": "newtons per coulomb", "g/ml": "grams per millilitre", "kg/cm^2": "kilograms per square centimetre",
}


def is_chemistry(n: Node) -> bool:
    """True for things like H_2SO_4 or 2NaOH + H_2 -> ..., false for x_1 or G_1 G_2."""
    s = re.sub(r"\s", "", _chem_text(n))
    if not s or re.search(r"[a-z]{3,}|[=<>≤≥√∫∑]", s):
        return False
    parts = re.split(r"[+→⇌]|(?<=[a-z\d)])-(?=[A-Z])", s)
    if re.search("[→⇌]", s):                                      # xO_2 in an equation: an unknown number of molecules
        parts = [re.sub(r"^\d*[a-z](?=[A-Z])", "", p) for p in parts]
    found = 0
    for p in parts:
        p = re.sub(r"^\d+|\^[\d+\-()]+$|[\[\]()\d,.^+\-_]", "", p)
        if not p:
            continue
        els = _elements(p)
        if not els:
            return False
        found += 1 if (len(set(els)) > 1 or p in ("O", "H", "N", "Cl", "Br", "S", "Na", "K", "Ca", "Mg", "Fe", "Zn", "Al", "Cu", "Ag")) else 0
    has_two = any(len(_elements(re.sub(r"[^A-Za-z]", "", p)) or []) > 1 for p in parts)
    diatomic = re.fullmatch(r"\d*(O_?2|H_?2|N_?2|Cl_?2|O_?3|Br_?2|F_?2|I_?2)", s) is not None
    ion = re.fullmatch(r"(Na|K|Ca|Mg|Fe|Zn|Al|Cu|Ag|H|Cl|Br|Li|Ba|Pb|Hg|Mn|Cr|Co|Ni)\^\(?\d?[+\-]\)?", s) is not None
    return found > 0 and (has_two or diatomic or ion)


def _chem_text(n):
    if n.k == "row":
        return "".join(_chem_text(x) for x in n.c)
    if n.k == "sub":
        return _chem_text(n.c[0]) + "_" + _chem_text(n.c[1])
    if n.k == "sup":
        return _chem_text(n.c[0]) + "^" + plain(n.c[1])
    if n.k == "subsup":
        return _chem_text(n.c[0]) + "_" + _chem_text(n.c[1]) + "^" + plain(n.c[2])
    if n.k == "fence":
        return n.v[0] + _chem_text(n.c[0]) + n.v[1]
    if n.k in ("over", "under"):
        return _chem_text(n.c[0])
    if n.k in ("num", "var", "op", "word"):
        return n.v
    if n.k == "text":
        return n.v.strip()
    return "=" if n.k != "unknown" else "abc"


def say(src, both_cases=frozenset(), before: str = "") -> str:
    """The formula in words. `before` is the text just before it, so that a power can join a unit (cm + ^2)."""
    n = src if isinstance(src, Node) else parse(src)
    p = plain(n)
    if p in UNITS and (re.search(r"\d\s*$", before) or p not in ("m^2", "m^3")):
        return UNITS[p]
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(.+)", p)
    if m and m.group(2) in UNITS and not re.fullmatch(r"m\^[23]", m.group(2)):
        return f"{m.group(1)} {UNITS[m.group(2)]}"
    m = re.fullmatch(r"(-?)(\d+(?:\.\d+)?)?°([CF])", p)
    if m:
        return f"{'minus ' if m.group(1) else ''}{m.group(2) or ''} degrees {'Celsius' if m.group(3) == 'C' else 'Fahrenheit'}".strip()
    chem = is_chemistry(n)
    text = _Voice(both_cases, chem).say(n)
    if chem:
        text = re.sub(r"\b([A-Z][a-z])\b", lambda k: " ".join(k.group(1).upper()) if k.group(1) in ELEMENTS else k.group(1), text)
    return text


def letters(src) -> set:
    """Every letter used in a formula, to find out which ones appear both as capital and small."""
    n = src if isinstance(src, Node) else parse(src)
    out = {n.v} if n.k == "var" and n.v.isascii() else set()
    for x in n.c:
        out |= letters(x)
    return out


def unknown_commands(src) -> list[str]:
    """LaTeX commands in this formula that the engine does not know. They are read out by name, so a listener should be warned."""
    found = []

    def walk(n):
        if n.k == "unknown":
            found.append(str(n.v))
        for x in n.c:
            if isinstance(x, Node):
                walk(x)
    walk(src if isinstance(src, Node) else parse(src))
    return found


def both_cases(sources) -> frozenset:
    """Letters that a question uses as capital and as small letter: only those get the word 'capital' or 'small'."""
    seen = set()
    for s in sources:
        seen |= letters(s)
    return frozenset(c for c in "abcdefghijklmnopqrstuvwxyz" if c in seen and c.upper() in seen)


# ---------------------------------------------------------------- the bare form for comparing

def _tight(n):
    """The bare form of a part, bracketed only when it is more than one thing."""
    s = plain(n)
    if len(s) <= 1 or n.k in ("num", "word", "fence", "fn") or (n.k == "row" and len(n.c) == 0):
        return s
    return f"({s})"


def _meet(parts):
    """Join, but keep two numbers apart when they would run into one: 1 1/2 is not 11/2."""
    s = ""
    for p in parts:
        s += ("␣" if s[-1:].isdigit() and p[:1].isdigit() else "") + p
    return s


def plain(n: Node) -> str:
    k = n.k
    if k == "row":
        out = []
        for i, x in enumerate(n.c):
            if x.k == "op" and x.v in ".?;":
                continue
            out.append(plain(x) + ("␣" if x.k in ("fn", "word") and i + 1 < len(n.c) else ""))
        return _meet(out).replace("␣(", "(")
    if k in ("num", "var", "word", "fn", "op", "unknown"):
        return {"csc": "cosec"}.get(n.v, n.v) if k == "fn" else n.v
    if k == "text":
        return re.sub(r"\s+", "", n.v)
    if k == "frac":
        return f"{_tight(n.c[0])}/{_tight(n.c[1])}"
    if k == "binom":
        return f"C({plain(n.c[0])},{plain(n.c[1])})"
    if k == "choose":
        return f"^{_tight(n.c[0])}{n.v}{_tight(n.c[1])}"
    if k == "sqrt":
        idx = plain(n.c[1]) if len(n.c) == 2 else ""
        return f"{idx + '√' if idx not in ('', '2') else '√'}{_tight(n.c[0])}"
    if k in ("sup", "sub", "subsup"):
        s = plain(n.c[0])
        sub = n.c[1] if k in ("sub", "subsup") else None
        sup = n.c[2] if k == "subsup" else n.c[1] if k == "sup" else None
        if sub is not None:
            t = _tight(sub)
            s += t if not t.startswith("(") else "_" + t      # x_1 and x1 count as the same reading
        if sup is not None:
            t = _tight(sup)
            s += {"∘": "°", "°": "°", "′": "′", "(′′)": "′′"}.get(t, "^" + t)
        return s
    if k == "acc":
        return plain(n.c[0]) if n.v in ("", "underline") else f"{n.v}({plain(n.c[0])})"
    if k in ("over", "under"):
        return f"{plain(n.c[0])}[{plain(n.c[1])}]"
    if k == "big":
        lo, hi = _tight(n.c[0]), _tight(n.c[1])
        return n.v + (f"_{lo}" if lo else "") + (f"^{hi}" if hi else "")
    if k == "fence":
        inner = n.c[0]
        if inner.k == "matrix" and not inner.v:
            return plain(Node("matrix", n.v[0], inner.c))
        return f"{n.v[0]}{plain(inner)}{n.v[1]}"
    if k in ("matrix", "cases"):
        rows = ";".join(",".join(plain(x) for x in (r.c if r.k == "row" and r.c else [r])) for r in n.c)
        return f"|{rows}|" if n.v == "|" else f"[{rows}]"
    if k == "lines":
        return "".join(plain(x) for x in n.c)
    return ""


# ---------------------------------------------------------------- MathML

def _mrow(s):
    return f"<mrow>{s}</mrow>"


def mathml(src, block=False) -> str:
    n = src if isinstance(src, Node) else parse(src)
    d = ' display="block"' if block else ""
    return f'<math xmlns="http://www.w3.org/1998/Math/MathML"{d}>{_mrow(_ml(n))}</math>'


def _ml(n):
    s = _element(n)
    return f'<mrow data-k="{" ".join(map(str, n.i))}">{s}</mrow>' if n.i and s else s


def _element(n):
    e = html.escape
    k = n.k
    if k == "row":
        out, gap = "", '<mspace width="0.17em"/>'
        for i, x in enumerate(n.c):                     # 2 sec 4β: a little air around the names of functions
            named = _named(x)
            piece = _ml(x)
            if x.k == "op" and x.v in "-+±∓" and (i == 0 or n.c[i - 1].k == "op" and n.c[i - 1].v not in ")]!"):
                piece = piece.replace("<mo>", '<mo form="prefix">', 1)                          # the minus of -3, not of 5 - 3
            out += (gap if named and i and n.c[i - 1].k != "op" and not _named(n.c[i - 1]) else "") + piece
            out += gap if named and i + 1 < len(n.c) and n.c[i + 1].k not in ("op", "fence") else ""
        return out
    if k == "num":
        return f"<mn>{e(n.v)}</mn>"
    if k == "var":
        return f"<mi>{e(n.v)}</mi>"
    if k == "word":
        return f'<mi mathvariant="normal">{e(n.v)}</mi>'
    if k in ("text", "unknown"):
        return f"<mtext>{e(n.v)}</mtext>"
    if k == "fn":
        return f"<mi>{e(n.v)}</mi><mo>&#x2061;</mo>"
    if k == "op":
        v = {"-": "−", "▁": "_"}.get(n.v, n.v)
        return f"<mo>{e(v)}</mo>"
    if k == "frac":
        return f"<mfrac>{_mrow(_ml(n.c[0]))}{_mrow(_ml(n.c[1]))}</mfrac>"
    if k == "binom":
        return f'<mrow><mo>(</mo><mfrac linethickness="0">{_mrow(_ml(n.c[0]))}{_mrow(_ml(n.c[1]))}</mfrac><mo>)</mo></mrow>'
    if k == "choose":
        return f"<mmultiscripts><mi>{n.v}</mi>{_mrow(_ml(n.c[1]))}<none/><mprescripts/><none/>{_mrow(_ml(n.c[0]))}</mmultiscripts>"
    if k == "sqrt":
        if len(n.c) == 2:
            return f"<mroot>{_mrow(_ml(n.c[0]))}{_mrow(_ml(n.c[1]))}</mroot>"
        return f"<msqrt>{_ml(n.c[0])}</msqrt>"
    if k == "sup":
        return f"<msup>{_mrow(_base(n.c[0]))}{_mrow(_ml(n.c[1]))}</msup>"
    if k == "sub":
        return f"<msub>{_mrow(_base(n.c[0]))}{_mrow(_ml(n.c[1]))}</msub>"
    if k == "subsup":
        return f"<msubsup>{_mrow(_base(n.c[0]))}{_mrow(_ml(n.c[1]))}{_mrow(_ml(n.c[2]))}</msubsup>"
    if k == "acc":
        sign = {"bar": "¯", "hat": "^", "vector": "→", "dot": "˙", "double dot": "¨", "tilde": "~", "line": "↔"}.get(n.v)
        if not sign:
            return _mrow(_ml(n.c[0]))
        return f'<mover accent="true">{_mrow(_ml(n.c[0]))}<mo stretchy="true">{sign}</mo></mover>'
    if k == "over":
        return f"<mover>{_mrow(_ml(n.c[0]))}{_mrow(_ml(n.c[1]))}</mover>"
    if k == "under":
        return f"<munder>{_mrow(_ml(n.c[0]))}{_mrow(_ml(n.c[1]))}</munder>"
    if k == "big":
        lo, hi = _ml(n.c[0]), _ml(n.c[1])
        op = f"<mi>{n.v}</mi>" if n.v.startswith("lim") else f'<mo largeop="true">{n.v}</mo>'
        if n.v in "∫∬∭∮":
            return f"<msubsup>{op}{_mrow(lo)}{_mrow(hi)}</msubsup>" if lo or hi else op
        if lo and hi:
            return f"<munderover>{op}{_mrow(lo)}{_mrow(hi)}</munderover>"
        return f"<munder>{op}{_mrow(lo)}</munder>" if lo else op
    if k == "fence":
        o, c = n.v
        left = f'<mo fence="true" stretchy="true">{e(o)}</mo>' if o else ""
        right = f'<mo fence="true" stretchy="true">{e(c)}</mo>' if c else ""
        return _mrow(left + _ml(n.c[0]) + right)
    if k in ("matrix", "cases"):
        body = "".join("<mtr>" + "".join(f"<mtd>{_mrow(_ml(x))}</mtd>" for x in (r.c if r.k == "row" and r.c else [r])) + "</mtr>" for r in n.c)
        o = "{" if k == "cases" else n.v
        c = "" if k == "cases" else CLOSE.get(n.v, "")
        left = f'<mo fence="true" stretchy="true">{o}</mo>' if o else ""
        right = f'<mo fence="true" stretchy="true">{c}</mo>' if c else ""
        return _mrow(f"{left}<mtable>{body}</mtable>{right}")
    if k == "lines":
        return "<mtable>" + "".join(f"<mtr><mtd>{_mrow(_ml(x))}</mtd></mtr>" for x in n.c) + "</mtable>"
    return ""


def _named(n):
    return n.k == "fn" or n.k in ("sup", "sub", "subsup") and n.c[0].k == "fn"


def _base(n):
    return _ml(n).replace("<mo>&#x2061;</mo>", "")


# ---------------------------------------------------------------- walking through a formula

class _Walk:
    """The formula as a tree of spoken parts. Every part gets a number, and the pieces of the formula that
    belong to it are marked with that number, so that a page can light them up while they are read."""

    def __init__(self, voice):
        self.v, self.count = voice, 0

    def part(self, nodes, label=""):
        k = self.count
        self.count += 1
        for n in nodes:
            n.i.append(k)
        n = row(list(nodes))
        out = {"k": k, "say": (label + ": " if label else "") + self.v.say(n)}
        parts = [p for p in self.inside(n) if p["say"].strip()]
        if len(parts) > 1 or (len(parts) == 1 and parts[0].get("parts")):
            out["parts"] = parts
        return out

    def inside(self, n):
        k, c = n.k, n.c
        if k == "row" and len(c) > 1:
            if len(c) > 3:                              # split at relations first, then at commas, then at plus and minus
                for split in (RELATIONS, set(",;"), set("+-±∓")):
                    if any(x.k == "op" and x.v in split for x in c[1:]):
                        groups = [[]]
                        for x in c:
                            if x.k == "op" and x.v in split and groups[-1]:
                                groups += [[x], []]
                            else:
                                groups[-1].append(x)
                        groups = [g for g in groups if g and not (len(g) == 1 and g[0].k == "op" and g[0].v in ",;")]
                        if len(groups) > 1:
                            return [self.part(g) for g in groups]
            groups = self.neighbours(c)
            return [self.part(g) for g in groups] if len(groups) > 1 else []
        if k == "frac" and not (_short(c[0]) and _short(c[1])):
            return [self.part([c[0]], "top"), self.part([c[1]], "bottom")]
        if k == "sqrt" and not _simple(c[0]):
            return [self.part([c[0]], "inside the root")]
        if k in ("sup", "sub", "subsup") and not (_simple(c[0]) and all(_simple(x) for x in c[1:])):
            names = {"sup": ["base", "power"], "sub": ["base", "index"], "subsup": ["base", "index", "power"]}[k]
            return [self.part([x], nm) for x, nm in zip(c, names)]
        if k == "fence":
            return self.inside(c[0]) if c[0].k in ("matrix", "cases") else [self.part([c[0]], "inside")] if not _simple(c[0]) else []
        if k == "big" and (plain(c[0]) or plain(c[1])):
            return [self.part([x], nm) for x, nm in zip(c, ("from", "to")) if plain(x)]
        if k in ("matrix", "cases"):
            rows = []
            for i, r in enumerate(c):
                cells = r.c if r.k == "row" and r.c else [r]
                p = {"k": self.count, "say": f"{'row' if k == 'matrix' else 'case'} {i + 1}: " + ", ".join(self.v.say(x) for x in cells)}
                self.count += 1
                for x in cells:
                    x.i.append(p["k"])
                p["parts"] = [self.part([x], f"column {j + 1}") for j, x in enumerate(cells)]
                rows.append(p)
            return rows
        if k == "lines":
            return [self.part([x], f"line {i + 1}") for i, x in enumerate(c)]
        return []

    @staticmethod
    def neighbours(items):
        """Letters and numbers that stand together stay together; every built piece is a part of its own."""
        groups = []
        for x in items:
            loose = x.k in ("num", "var", "op", "fn")
            if groups and loose and groups[-1][0]:
                groups[-1][1].append(x)
            else:
                groups.append((loose, [x]))
        return [g for _, g in groups]


def steps(src, both_cases=frozenset()) -> dict:
    """The formula as a tree of spoken parts: {"k": number, "say": words, "parts": [...]}. Small formulas have no parts."""
    n = src if isinstance(src, Node) else parse(src)
    return _Walk(_Voice(both_cases, is_chemistry(n))).part([n])


_UNIT_ONLY = re.compile(r"(?:(?:[kMGmcdnµμ]|\\mu\s*)?(?:N|m|g|s|Pa|J|W|V|A|Hz|K|mol|L|l|cal|h|hr|min|sec|rad|C|F|T|\\Omega|Ω)(?:\^\{?-?\d\}?)?(?:[\s/.·]|\\cdot|\\,|-)*)+")


def formula(latex: str, both_cases=frozenset(), before: str = "") -> dict:
    """Everything a page needs to show, say and explore one formula."""
    n = parse(latex)
    words = say(n, both_cases, before)
    walk = steps(n, both_cases)
    walk["say"] = words
    ml = mathml(n)
    if re.search(r"\d\s*$", before) and _UNIT_ONLY.fullmatch(latex.strip()):
        ml = re.sub(r"<mi>", '<mi mathvariant="normal">', ml)      # 70 N/mm²: units stand upright
        walk.pop("parts", None)
    return {"say": words, "mathml": ml, "steps": walk if "parts" in walk else None, "plain": plain(n)}
