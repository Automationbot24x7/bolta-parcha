"""The bare form of a piece of a question: what is left when typography is taken away.

Two readings count as the same when their bare forms are the same. The bare form keeps every word,
number, sign, exponent and bracket, and drops what a listener never hears: line breaks, spaces,
full stops, quotation marks, hyphens, bold type, and the different ways of writing the same formula.
"""
from __future__ import annotations

import html
import re
import unicodedata

from .maths import OPS, SUPER, SUBSC, VULGAR, parse, plain

_MATH = re.compile(r"\$\$(.+?)\$\$|\\\[(.+?)\\\]|\\\((.+?)\\\)|\$([^$]+?)\$", re.S)
_SIGNS = {"−": "-", "–": "-", "\u2014": "-", "‐": "-", "‑": "-", "·": ".", "∙": ".", "•": " ", "“": '"', "”": '"', "‘": "'", "’": "'",
          "₨": "₹", "º": "°", "˚": "°", "µ": "μ", "Σ": "∑", "Π": "∏", "⩽": "≤", "⩾": "≥", "…": "...", "×": "×", "✕": "×", "∆": "Δ", "\u00a0": " ", "\u200b": ""}


_COMMAND = re.compile(r"\\([a-zA-Z]+)(?![a-zA-Z])")
_LOOSE_SCRIPT = re.compile(r"(?<![\w$\\])((?:[A-Za-z0-9()\[\]]+(?:[_^](?:\{[^{}\s]{1,12}\}|[+\-]?\w|[+\-]))+)+[A-Za-z0-9()\[\]]*)(?![\w$])")
_GRID_HEAD = re.compile(r"(?m)^([\s|]*(?:[(\[]?[a-d][)\]])?[\s|]*)A[\s|]+B[\s|]+C(?:[\s|]+D(?:[\s|]+E)?)?[\s|]*$")


_SENTENCE = re.compile(r"\$([^$\n]*?)\\(?:text|mathrm|textrm|mbox)\s*\{(\s*[A-Za-z]+(?:\s+[A-Za-z]+)+\s*|\s*(?:[Ll]et|[Ii]f|and|or|where|then|when|for|is)\s*)\}([^$\n]*)\$")


# 1\cdot 2 is the printed 1·2 with its decimal point half way up, as these papers print it; products carry a ×.
# Chains (3 · 2 · 1) and powers (2 · 10^3) are left alone.
_RAISED = re.compile(r"(?<![\d.·])(?<!cdot )(?<!cdot)(\d+)\s*(?:\\cdot(?![a-zA-Z])\s*|[·⋅])\s*(\d+)(?!\d|\s*(?:\\cdot|[·⋅])\s*\d|\s*\^)")


def _free_sentence(m):
    """$B = \\{y; y \\text{ is a prime number}\\}$: the words are words. Inside a fraction, or in the lines behind one big brace, they stay where they are."""
    a, words, b = m.groups()
    if a.count("\\begin") != a.count("\\end"):
        return m.group(0)
    plain_a = a.replace("\\{", "").replace("\\}", "")
    if plain_a.count("{") != plain_a.count("}") or len(re.findall(r"\\left\b", a)) != len(re.findall(r"\\right\b", a)):
        return m.group(0)
    return (f"${a}$" if a.strip() else "") + f" {words.strip()} " + (f"${b}$" if b.strip() else "")


def _outside(s, change):
    """Apply a change to everything that is not inside a $formula$."""
    out, last = [], 0
    for m in re.finditer(r"\$[^$\n]+\$", s):
        out += [change(s[last:m.start()]), m.group(0)]
        last = m.end()
    return "".join(out + [change(s[last:])])


def _loose_latex(t):
    """LaTeX without dollar signs: Na_2CO_3, \\rightarrow, 50\\%."""
    t = re.sub(r"[\w.]*\\(?:d?frac\s*\{[^{}$]*\}\s*\{[^{}$]*\}|sqrt\s*(?:\[\d\])?\{[^{}$]*\})", lambda m: f"${m.group(0)}$", t)
    if re.search(r"\$[^$\n]+\$", t):
        return _outside(t, _loose_latex)
    t = re.sub(r"\\(?:text|mathrm|textrm|mbox)\s*\{([^{}]*)\}", r"\1", t)
    t = _LOOSE_SCRIPT.sub(lambda m: m.group(0) if "__" in m.group(1) else f"${m.group(1)}$", t)
    t = _COMMAND.sub(lambda m: OPS.get(m.group(1), m.group(0)), t)
    return re.sub(r"\\([{}%&#$ ])", r"\1", t)


def _html_table(m):
    """An HTML table as lines with | between the cells."""
    rows = [re.findall(r"<t[dh]\b[^>]*>(.*?)(?=</t[dh]>|<t[dh]\b|$)", r, re.S | re.I) for r in re.split(r"</?tr\b[^>]*>", m.group(1), flags=re.I)]
    rows = [[re.sub(r"\s+", " ", re.sub(r"<br\s*/?>", " ", c, flags=re.I)).strip() for c in r] for r in rows if r]
    return "\n" + "\n".join("| " + " | ".join(r) + " |" for r in rows) + "\n"


def _figure_word(m):
    """'as shown in [figure]. Find ...': the word is printed there. The mark of the drawing goes behind the sentence."""
    end = re.search(r"[.?!:;](?=\s|$)|(?=\s\([a-eA-E]\)\s)|$", m[2]).end()
    return f"{m[1]} figure{m[2][:end]} [figure]{m[2][end:]}"


def tidy_markup(s: str) -> str:
    """Bring the many ways of marking up a page (HTML, Markdown, LaTeX brackets) to plain text plus $formulas$."""
    s = html.unescape(s)
    for form in (r"<math\b[^>]*>(.+?)</math>", r"\\\[(.+?)\\\]", r"\\\((.+?)\\\)", r"\$\$(.+?)\$\$"):         # Patram's own marks, then the LaTeX ones
        s = re.sub(form, lambda m: f"${' '.join(m.group(1).split())}$", s, flags=re.S | re.I)
    s = re.sub(r"(\S*?)<sup>\s*(.*?)\s*</sup>", r"\1$^{\2}$", s, flags=re.S | re.I)
    s = re.sub(r"(\S*?)<sub>\s*(.*?)\s*</sub>", r"\1$_{\2}$", s, flags=re.S | re.I)
    s = re.sub(r"<img\b[^>]*>", " [figure] ", s, flags=re.I)
    s = re.sub(r"<table\b[^>]*>(.*?)</table>", _html_table, s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</(p|div|li|tr|h\d|table)>", "\n", s, flags=re.I)
    s = re.sub(r"</t[dh]>\s*(?=<t[dh])", " | ", s, flags=re.I)
    s = re.sub(r"</u>[ \t]*<u>", "  ", s, flags=re.I)                                  # two underlined parts side by side stay two parts
    s = re.sub(r"</?(?:[ibuspaq]|[a-zA-Z][a-zA-Z0-9]+)(?:\s+[\w:-]+\s*=[^<>]{0,200})?\s*/?>", "", s)      # tags, and not $<l, m, n>$ or $<v^2>$
    s = re.sub(r"(\$[^$\n]*?)<\s*([^<>$=,\n]{1,12}(?:,[^<>$=,\n]{1,12}){1,4}?)\s*>(?=[^$\n]*\$)", r"\1\\langle \2 \\rangle ", s)
    s = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"\2", s)
    s = re.sub(r"(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])", r"\1", s)
    s = re.sub(r"^\s{0,3}#{1,6}\s+", "", s, flags=re.M)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " [figure] ", s)                          # picture marks
    s = re.sub(r"^[\s|:]*-{3,}[\s|:\-]*$", "", s, flags=re.M)                       # the ruler line of a Markdown table
    s = re.sub(r"\\underline\s*\{\s*(\\hspace\*?\s*\{[^}]*\}|\\quad|\\qquad|[\s~\\,;]*)*\s*\}", " ____ ", s)
    s = re.sub(r"(?im)\b(in|the|of|from|this|per|following|see|and|given) +\[figure\](.*)$", _figure_word, s)
    s = _GRID_HEAD.sub(r"\1", s)                                                    # the letters above the digits of a code
    s = _SENTENCE.sub(_free_sentence, s)
    s = _outside(s, _loose_latex)
    return raised_points(s)


def raised_points(s: str) -> str:
    return _RAISED.sub(r"\1.\2", s)


def _signs(s):
    s = unicodedata.normalize("NFC", s)
    for a, b in _SIGNS.items():
        s = s.replace(a, b)
    return s


def _plain_letters(m):
    """Amarā, Ṛgveda: nobody hears the marks. A single letter keeps them: x̄ is a mean."""
    return "".join(c for c in unicodedata.normalize("NFD", m.group(0)) if not unicodedata.combining(c)) if len(m.group(0)) > 2 else m.group(0)


def _words(s: str) -> str:
    """Ordinary text to its bare form."""
    s = re.sub(r"\w*[\u00c0-\u024f\u1e00-\u1eff]\w*", _plain_letters, _signs(s))
    s = re.sub(r"\|\s*[-:]\s*(?=[A-Za-z])", "| ", s)                                    # '| - Mizoram': the dash that joins two printed columns
    s = re.sub(r"(?<=[a-z])-[ \t]*\n\s*(?=[a-z])", "", s)                              # a word split at the end of a line
    s = re.sub(r"(?m)^\s*[-–•·▪*]\s+(?=[(\"'“‘]?[A-Za-z]{2})", " ", s)                  # the dot or dash in front of a list item
    s = re.sub(r"(?m)(?:^\s*[(\[]?|(?<=\s)[(\[])\s?[a-eA-E]\s?[)\]](?=\s|$)", " ", s)      # the labels (a) (b) (c) (d)
    s = re.sub(r"(?:(?<=\s)|^)\([a-e]\)", " ", s)
    s = s.replace("[figure]", " ").replace("&", " and ")
    s = re.sub(r"[\[(]\s*([PQRST])\s*[\])]", r" \1 ", s)                            # [P] and (P) in sentence-order questions
    s = re.sub(r"(?<=\d)-(?=[A-Za-z]{2,})", " ", s)
    s = re.sub(r"(?<=\b[A-Za-z])-\s+(?=[a-z]{2})", "-", s)                             # x- axis
    s = re.sub(r"\\_|_", "▁", s)
    s = re.sub(r"▁[▁\s]*▁|▁|\.{4,}|-{3,}", " ▁ ", s)                  # a printed gap to fill in, however long
    s = re.sub(r"\.{3}", " ", s)
    s = re.sub(r"\\(times|cdot|leq|geq|neq|le|ge|ne|pm|degree|circ|%)", lambda m: OPS.get(m.group(1), m.group(1)), s)
    out = []
    for ch in s:
        if ch in SUPER:
            out.append("^" + SUPER[ch])
        elif ch in SUBSC:
            out.append(SUBSC[ch])
        elif ch in VULGAR:
            out.append(" %d/%d " % VULGAR[ch])
        else:
            out.append(ch)
    s = re.sub(r"(\^[\d+\-n])(?:\^)([\d+\-n])", r"\1\2", "".join(out))
    s = re.sub(r"\bRs\.?\s*(?=\d)", "₹", s)
    s = re.sub(r"(?<=\d)\s*per\s*cent\b", "%", s)
    s = re.sub(r"(?<=\d),(?=\d{2,3}(?:,\d{2,3})*(?!\d))(?!\s)", "", s) if re.search(r"\d,\d{3}\b", s) else s
    s = re.sub(r"(?<=[\d)])[ \t]*[xX][ \t]*(?=[\d(])", "×", s)
    s = re.sub(r"(?<=[a-z]{2})-(?=[A-Za-z])|(?<=[A-Za-z])-(?=[A-Za-z][a-z]{2})", "", s)   # hyphens inside words, not x-y
    s = re.sub(r"(?<=[A-Za-z]{2})\s*-\s+(?=[A-Za-z]{2})|(?<=[A-Za-z]{2})\s+-\s*(?=[A-Za-z]{2})", " ", s)   # dashes between words
    s = re.sub(r"^\s*-(?=[a-z]{2,})", "", s)                                             # $n$-link
    s = re.sub(r"(?<=\w)'(?=\w)", "", s)
    s = re.sub(r'["\'`;:?!|]', " ", s)
    s = re.sub(r"\.(?!\d)|(?<!\d)\.(?=\s)", " ", s)                    # full stops, not decimal points
    s = re.sub(r",(?!\s*-?\d)|(?<![\d])\s*,", " ", s)                  # commas, except between two numbers
    s = re.sub(r"\s*,\s*", ",", s)
    return re.sub(r"\s+", " ", s)


def _join(s: str) -> str:
    s = re.sub(r"(?<=\d)\s+(?=\d)", "␣", s)
    return "".join(_case(w) for w in s.split())


def _case(w):
    """Small letters for words; single letters and short all-capital groups (ABC, NATO) keep their case."""
    core = re.sub(r"[^A-Za-z]", "", w)
    mixed = re.search(r"[a-z][A-Z]", core) and len(core) <= 8                          # JuLY is not july
    unit = re.fullmatch(r"[^A-Za-z]*[A-Za-z]{1,3}(?:/[A-Za-z]{1,3}\b)+[^A-Za-z]*", w)                  # N/mm
    return w if len(core) <= 1 or mixed or unit or (core.isupper() and len(core) <= 5) else w.lower()


def _formula(src: str) -> str:
    s = plain(parse(re.sub(r"(?<=\d)\s*:\s*(?=\d)", r"\\;:\\;", _signs(src)).replace("...", r"\ldots ")))
    s = re.sub(r"(?<=\d):(?=\d)", "␣", s)
    s = s.replace("·", "×") if re.search(r"\d·\d", s) else s
    s = s.replace("′", "").replace("△", "Δ").replace("Σ", "∑").replace("Π", "∏")      # one sign in print, whichever command wrote it
    s = s.replace(";", ",") if "matrix" in src else s                                 # the rows of a matrix stay apart
    s = re.sub(r"[;?:]", "", s)
    s = re.sub(r"\^\(?(st|nd|rd|th)\)?(?![A-Za-z])", r"\1", s)                         # 2^{nd} is heard as 2nd
    s = re.sub(r"(?<=[^\d]),|,(?=[^\d\-])", lambda m: ",", s)
    s = re.sub(r"(^|[=(,])\(-([\w.]+)\)/", r"\1-\2/", s)                               # the minus in front of a fraction or on top of it
    words = re.fullmatch(r"[A-Za-z]{2,}", s)
    return _case(s) if words else s


_FUNCTION = re.compile(r"(?<![A-Za-z\\])(cosec|sec|cot|tan|sin|cos|log|ln) ?\$")


def spaced(text: str):
    """Pieces of the text after clean-up, word gaps kept: [(piece, is it a formula?), ...]."""
    s = tidy_markup(text or "").replace("\\csc", "\\cosec")
    s = re.sub(r"\$([A-Z]{2,6})\$", r"\1", s)                       # decimal-to-$BCD$
    if "$" in s and _FUNCTION.search(s):                           # cosec$\\theta$ - cot$\\theta$
        cut = s.split("$")
        for i in range(0, len(cut) - 1, 2) if len(cut) % 2 else ():
            if m := _FUNCTION.search(cut[i] + "$"):
                cut[i], cut[i + 1] = cut[i][:m.start()], "\\" + m[1] + " " + cut[i + 1]
        s = "$".join(cut)
    out, last = [], 0
    for m in _MATH.finditer(s):
        out.append((_words(s[last:m.start()]), False))
        body = next(g for g in m.groups() if g is not None)
        f = _formula(body)
        out.append((f, not re.fullmatch(r"[A-Za-z]{2,}|\d+(\.\d+)?%?|[A-Z]", f)))      # $5$ and $A$ are not really formulas
        last = m.end()
    out.append((_words(s[last:]), False))
    return [p for p in out if p[0].strip()]


def bare(text: str) -> str:
    """The bare form of text with $formulas$ in it."""
    joined = ""
    for p in [_join(piece) if not f else piece for piece, f in spaced(re.sub(r"\$\s*,", "$\ue005", re.sub(r",\s*\$", "\ue005$", text or "")))]:      # the comma in ($\sqrt{2}$, 0)
        joined += ("␣" if joined[-1:].isdigit() and p[:1].isdigit() else "") + p
    return _soften(joined.replace("\ue005", ","))


def _soften(s):
    """Last differences that nobody hears."""
    s = s.replace("·°", "°")                                      # W/m²·°C, inside a formula or outside
    s = s.replace("percent", "%").replace("ohms", "Ω")
    s = re.sub(r"[.,]+$", "", s)
    s = re.sub(r"(?<!\d),|,(?!-?\d)", "", s)          # commas, except between two numbers
    s = re.sub(r"\.(?!\d)", "", s)
    return re.sub(r"(?<!\d)␣|␣(?!\d)", "", s)


def code_grid(text: str) -> str | None:
    """'A 2 B 4 C 1 D 3', 'A-2, B-4, C-1, D-3' and '2 4 1 3' are one and the same option of a match-the-lists question."""
    t = re.sub(r"[$\\{}|,;:.\-–()→]|&nbsp;", " ", text).split()
    if len(t) >= 6 and len(t) % 2 == 0 and all(re.fullmatch(r"[A-E]", x) for x in t[0::2]) and all(re.fullmatch(r"\d|[ivxIVX]+", x) for x in t[1::2]):
        return " ".join(t[1::2])
    n = len(t) // 2
    if len(t) >= 6 and len(t) % 2 == 0 and all(re.fullmatch(r"[A-E]", x) for x in t[:n]) and all(re.fullmatch(r"\d", x) for x in t[n:]):
        return " ".join(t[n:])
    if 3 <= len(t) <= 5 and all(re.fullmatch(r"\d", x) for x in t):
        return " ".join(t)
    return None


def bare_option(text: str) -> str:
    grid = code_grid(tidy_markup(text or ""))
    return "grid" + grid.replace(" ", "") if grid else bare(text)
