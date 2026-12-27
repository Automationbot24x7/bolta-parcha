"""Was a question read right? Compared the way it is heard, word by word and sign by sign.

The printed question (from the hand-checked key) is laid along the text a system produced for the whole page,
wherever it fits best. What is left over after typography is taken away (see bare.py) are real differences:
a word, a number, a sign, a missing line. The same function judges every system.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

import numpy as np

from .bare import spaced, tidy_markup

_TOKEN = re.compile(r"\d+(?:\.\d+)?|[A-Za-z]+|[α-ωΑ-Ω]|[^\s,␣]")
_SHORT_WORDS = {"in", "is", "of", "to", "at", "on", "or", "an", "as", "by", "it", "if", "we", "he", "be", "do", "so", "no", "my", "us", "up", "go", "me", "am"}
NEGATIONS = {"not", "no", "never", "neither", "nor", "none", "cannot", "except", "without", "incorrect", "incorrectly", "false", "only", "least", "unlike"}
BRACKETS = set("()[]{}")
SPECKS = set("©®~°-=*|'«»▁¢§_<>\\/")


def _without_accents(text):
    """Vijñāna and Vijnana are the same to the ear."""
    return re.sub(r"[À-ÖØ-öø-ɏḀ-ỿ]", lambda m: unicodedata.normalize("NFKD", m.group())[0], text)


def tokens(text: str):
    """Words, numbers and signs of a text, each with a flag: does it come from a formula?"""
    out = []
    for piece, is_formula in spaced(text):
        piece = piece if is_formula else _without_accents(piece)
        for t in _TOKEN.findall(piece):
            if re.fullmatch(r"[P-T]{3,5}", t):                    # SQRP, an order of sentences: heard letter by letter
                out += [(x, is_formula) for x in t]
                continue
            if t.isalpha() and t.isascii():
                if len(t) >= 3 or t.lower() in _SHORT_WORDS:
                    t = t.lower()
            out.append((t, is_formula))
    return out


def _lay_along(key, got):
    """Best place for the key inside the text of the page. Returns pairs (i, j); a missing side is None."""
    m, n = len(key), len(got)
    if not m:
        return []
    if not n:
        return [(i, None) for i in range(m)]
    ids = {}
    k = np.array([ids.setdefault(t, len(ids)) for t in key])
    g = np.array([ids.setdefault(t, len(ids)) for t in got])
    pos = 2 * np.arange(n + 1, dtype=np.int32)
    D = np.zeros((m + 1, n + 1), dtype=np.int32)
    there, cost = set(got), []                                    # another word costs 2, a misspelled one 1, a missing one 2
    for i in range(1, m + 1):
        c = (g != k[i - 1]) * 2
        if len(key[i - 1]) >= 6 and key[i - 1] not in there:
            for word in there:
                if abs(len(word) - len(key[i - 1])) <= 2 and _nearly(key[i - 1], word):
                    c[g == ids[word]] = 1
        cost.append(c)
        t = np.empty(n + 1, dtype=np.int32)
        t[0] = 2 * i
        t[1:] = np.minimum(D[i - 1, :-1] + c, D[i - 1, 1:] + 2)
        D[i] = np.minimum.accumulate(t - pos) + pos
    j = int(np.argmin(D[m]))
    i, pairs = m, []
    while i > 0:
        if j > 0 and D[i, j] == D[i - 1, j - 1] + cost[i - 1][j - 1]:
            pairs.append((i - 1, j - 1)); i -= 1; j -= 1
        elif D[i, j] == D[i - 1, j] + 2:
            pairs.append((i - 1, None)); i -= 1
        else:
            pairs.append((None, j - 1)); j -= 1
    return pairs[::-1]


def differences(key_tokens, got_tokens):
    """Runs of tokens that differ: {"printed": [...], "read": [...], "formula": bool, "markers": bool}.
    Spacing and capital letters of whole words are left out. "markers" is true when all that is missing
    are the numbers in front of the statements of a list."""
    key = [t[0] for t in key_tokens]
    got = [t[0] for t in got_tokens]
    runs, a, b, idx, math = [], [], [], [], False

    def close():
        nonlocal a, b, idx, math
        if a or b:
            x, y = "".join(a), "".join(b)
            if x != y and not (len(x) >= 4 and x.lower() == y.lower()):
                runs.append({"printed": a, "read": b, "formula": math, "markers": bool(idx) and all(len(key_tokens[i]) > 2 and key_tokens[i][2] for i in idx)})
        a, b, idx, math = [], [], [], False

    last_math = False
    for i, j in _lay_along(key, got):
        if i is not None and j is not None and key[i] == got[j]:
            close()
            last_math = key_tokens[i][1]
            continue
        if i is not None:
            a.append(key[i]); idx.append(i); math = math or key_tokens[i][1]
        if j is not None:
            b.append(got[j])
        if i is None and last_math:
            math = True
    close()
    return runs


_MARKER = re.compile(r"^\s*[(\[]?\s*(\d{1,2}|[ivx]{1,4}|[IVX]{1,4}|[A-F])\s*[.)\]:]\s")


def printed_tokens(text: str):
    """Tokens of the printed question; the third flag marks the number in front of a listed statement."""
    out = []
    for line in tidy_markup(text).split("\n"):
        m = _MARKER.match(line)
        toks = tokens(line)
        at = next((k for k, t in enumerate(toks[:3]) if m and t[0] == m.group(1)), None)
        out += [(t, f, k == at) for k, (t, f) in enumerate(toks)]
    return out


def _nearly(a: str, b: str) -> bool:
    """One long word that is off by a letter or two."""
    if min(len(a), len(b)) < 6 or not (a.isalpha() and b.isalpha()):
        return False
    same = sum(x.size for x in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())
    return max(len(a), len(b)) - same <= 2


def weigh(run, loose, both=frozenset()) -> str:
    """How bad is one difference?
      none      nobody hears it
      order     the number of a statement (or of a neighbouring question) stands in another place
      spelling  a long word off by a letter or two, or a speck read as a sign
      wrong     everything else
    `loose` holds the numbers that may float about: missing statement numbers and the question numbers of the page.
    `both` holds the letters that this question prints as capital and as small letter: only for these the case matters."""
    a, b, math = run["printed"], run["read"], run["formula"]
    if not math and all(t in BRACKETS for t in a + b):
        return "none"
    if a == ["×"] and b in (["x"], ["X"]):
        return "none"
    if len(a) == len(b) and all(x == y or x.lower() == y.lower() and x.lower() not in both for x, y in zip(a, b)):
        return "none"                                   # K_w for K_W
    if not a and re.fullmatch(r"(\W?\w{1,2}\W ?)+", "".join(b)) and "(" in b and ")" in b and not math:
        return "none"                                   # a misread option label such as (ec) for (c)
    if (not a or run["markers"]) and all(t in loose for t in b):
        return "order"
    if not a and not math and len(b) <= 2 and all(t in SPECKS for t in b):
        return "spelling"                               # dirt on the scan, read as a sign between two words
    if len(a) == len(b) == 1 and _nearly(a[0], b[0]):
        return "spelling"
    if _nearly("".join(a), "".join(b)) and a and b and not (set(a + b) & NEGATIONS):
        return "spelling"
    return "wrong"


def kind(run) -> str:
    """What sort of error it is, for the error table."""
    a, b, math = run["printed"], run["read"], run["formula"]
    both = a + b
    if len(a) >= 4 and not b:
        return "missing words"
    if len(b) >= 4 and not a:
        return "extra words"
    if len(a) >= 6 or len(b) >= 6:
        return "scrambled or missing part"
    if any(t in NEGATIONS for t in both) and [t for t in a if t in NEGATIONS] != [t for t in b if t in NEGATIONS]:
        return "a 'not' or 'only'"
    if any(re.fullmatch(r"\d+(\.\d+)?", t) for t in both) and [t for t in a if t[0].isdigit()] != [t for t in b if t[0].isdigit()]:
        return "a number"
    if math or any(not t.isalnum() for t in both):
        return "a sign or symbol"
    return "a word"


def variants(printed: str):
    """The printed question, and the other orders in which a table can fairly be read out:
    both rows of a heading joined ('List I (Game)'), or one list after the other."""
    yield printed
    lines = printed.split("\n")
    rows = [i for i, l in enumerate(lines) if " | " in l]
    if len(rows) < 3 or rows != list(range(rows[0], rows[-1] + 1)):
        return
    cells = [lines[i].split(" | ") for i in rows]
    if len({len(c) for c in cells}) != 1:
        return
    before, after = lines[:rows[0]], lines[rows[-1] + 1:]
    joined = [[f"{a} {b}" for a, b in zip(cells[0], cells[1])]] + cells[2:]
    headed = all(re.match(r"^\s*\(", c) for c in cells[1])
    if headed:
        yield "\n".join(before + [" | ".join(r) for r in joined] + after)
    for table in ([cells, joined] if headed else [cells]):
        yield "\n".join(before + ["\n".join(col) for col in zip(*table)] + after)


def judge(printed: str, page_tokens, question_numbers=()) -> dict:
    """One question against everything a system read on the page.
      right     every word, number and sign, in the printed order
      slip      only list numbers out of place, or one or two long words off by a letter or two
      wrong     anything else"""
    results = (_judge(v, page_tokens, question_numbers) for v in variants(printed))
    return min(results, key=lambda r: ("right slip wrong".split().index(r["level"]), len(r["errors"])))


def _judge(printed, page_tokens, question_numbers):
    toks = printed_tokens(printed)
    runs = differences(toks, page_tokens)
    loose = {str(n) for n in question_numbers} | {t for r in runs if r["markers"] for t in r["printed"]}
    single = {t[0] for t in toks if len(t[0]) == 1 and t[0].isalpha()}
    both = frozenset(c.lower() for c in single if c.swapcase() in single)
    weighed = [(weigh(r, loose, both), r) for r in runs]
    wrong = [r for w, r in weighed if w == "wrong"]
    slips = [(w, r) for w, r in weighed if w in ("order", "spelling")]
    level = "right" if not wrong and not slips else "slip" if not wrong and sum(w == "spelling" for w, _ in slips) <= 2 else "wrong"
    return {"level": level, "errors": [{"kind": kind(r), "printed": " ".join(r["printed"]), "read": " ".join(r["read"])} for r in wrong]
            + [{"kind": w, "printed": " ".join(r["printed"]), "read": " ".join(r["read"])} for w, r in slips]}
