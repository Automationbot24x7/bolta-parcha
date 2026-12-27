"""From the running text of a page to single questions with their four options."""
from __future__ import annotations

import re

from .bare import tidy_markup

_NUMBER = re.compile(r"^\s*(?:Q(?:uestion)?\.?\s*(?:No\.?\s*)?(?=\d{1,3}\b)|(?=\d{1,3}\s*[.):]))(\d{1,3})(?!\s*(?:to|and|&|-|–)\s*\d)\s*[.):]?\s*(?=\S|$)", re.I)     # 12. 12) Q12. Q.12
LETTERS = "abcde"
_ANGLED = re.compile(r"(?m)^\s*[<\[](\d{1,3})[>\]]\s*[.:)]?\s*")                      # <31>. for 31.
_OPTION = re.compile(r"(?:(?<=\s)|^)[(\[]\s*([a-eA-E])\s*[)\]]\s*")
_DIGIT = re.compile(r"(?:(?<=\s)|^)[(\[]\s*([1-5])\s*[)\]]\s*")
_FOR_BLIND = re.compile(r"(?im)^\W*(?:note\W+)?(?:the following (?:question|item) is )?(?:only )?for (?:the )?(?:visual(?:ly)?[ -](?:impaired|handicapped|challenged)|blind)\b[^\n]*?(?:students?|candidates?|examinees?|only)\b[^\n]{0,60}$")
_RULES_OF_EXAM = re.compile(r"instructions|candidates?\b|answer[ -]?(?:sheet|book)|invigilat|question paper|booklet|sections?\b|compulsory|marks\b|time allowed|duration|calculator", re.I)
_SHARED = re.compile(r"^\s*(?:\W{0,3}\s*)(directions?\b|passage\b|for the (?:next|following)\b|consider the following (?:for|information for|passage)|read the (?:following|passage|information)|"
                     r"the following \w+ ?\(?\d* ?\)? ?items|(?:items?|questions?|q\.?)(?: ?nos?\.?)? ?\d+ ?(?:to|and|-|–)|items? \d+|part\W+[a-c]\b|section\b|directions for|shared\s*:|"
                     r"each of the (?:following|next)|in the following (?:passage|items)|antonyms|synonyms|spotting errors|ordering of|sentence improvement|fill in|cloze|comprehension)", re.I)


_CODE = r"[A-Z0-9]{1,8}(?:\s*[-–\u2014/]\s*[A-Z0-9]{1,8}){1,5}"
_FOOT = re.compile(r"(?=.*\w)\W*(?:[Pp]\W{0,2}[Tt]\W{0,2}[Oo]|\d{1,3}|" + _CODE + r"|[a-z]{1,4}(?:-[a-z]{1,4}){2,}|[Pp]age\W+\d+.*|[Cc]ontd)\W*|\W*[★☆✦✶]{2,}\W*")


def _blank_head(text):
    """A reading may begin with the foot of the page. Such lines are blanked, so that every other word keeps its place."""
    lines = text.split("\n")
    k = next((i for i, l in enumerate(lines) if l.strip() and not _FOOT.fullmatch(l)), 0)
    return "\n".join([" " * len(l) for l in lines[:k]] + lines[k:]) if any(re.search(r"[A-Za-z]", l) for l in lines[:k]) else text


def without_foot(text, written=False):
    """A page without what stands at its foot: page number, booklet code, P.T.O. On a page of written questions a second number is the marks of the last one."""
    text = _blank_head(text) if written else text
    lines, numbers = text.rstrip().split("\n"), 0
    while len(lines) > 1 and (not lines[-1].strip() or _FOOT.fullmatch(lines[-1])):
        numbers += bool(re.fullmatch(r"\W*\d{1,3}\W*", lines[-1]))
        if written and numbers > 1:
            break
        lines.pop()
    return "\n".join(lines)


# the model talks about the page instead of reading it, or before it does
_TALK = re.compile(r"\A\s*(?:The|This) (?:page|image|picture|scan|sheet|column|(?:printed |exam )?paper)\b[^\n]*?(?:\b(?:does not|doesn'?t|do not|shows? no|contains? no|has no|is (?:blank|empty))\b|\b(?:columns?|sheet|table)\b[^\n]*:[ \t]*$)[^\n]*(?:\n+|\Z)", re.M)
_INDIC = re.compile(r"[\u0900-\u0d7f][\u0900-\u0d7f\u200b-\u200d \t\d.,;:'\"()/?!‘’“”–-]*")
_HEADS = re.compile(r"\W*(?:[QS]\W*)?(?:No|Number|Questions?|Marks?|(?:Left|Right) column)?\W*", re.I)              # the first row of such a table
_SECTION = re.compile(r"^\W*section\W{1,3}(?:[A-F]|[IVX]+|\d)\b", re.I)
_BARE = re.compile(r"^\s*(\d{1,3})\s+(?=[A-Z(\[\ue000\"'‘“])")                                                   # 26 The cartoon below
_ALONE = re.compile(r"^\s*(\d{1,3})\s*$")                                                                        # 28, and the question in the next line
_RULE = re.compile(r"[\s|:-]*")


def two_languages(text):
    own, english = len(re.findall(r"[\u0900-\u0d7f]", text)), len(re.findall(r"[A-Za-z]", text))
    return 0.2 * (own + english) < own < 0.85 * (own + english)


def _in_english(text):
    """A page that prints everything twice, in the language of the State and in English: the English words are kept."""
    if not two_languages(text):
        return text
    lines = [(l, _INDIC.sub(" ", l) if _INDIC.search(l) else l) for l in text.split("\n")]
    return "\n".join(re.sub(r"[ \t(/]+$", "", new) if old != new else old for old, new in lines if old == new or re.search(r"[A-Za-z\d$]", new))


_LABEL = re.compile(r"\W{0,3}?(?:Q\W{0,2})?(?:\d{1,2}\s*[.)]\s*)?(?:[(\[]\s*[a-j]\s*[)\]]\s*)?(?:[(\[]\s*[ivx]+\s*[)\]])?")
_TWO_HEADINGS = re.compile(r"(?m)^\W*(?:खण्ड|खंड|भाग)\W{0,3}(?:[A-F\u0900-\u097f]{1,2}\W*)?(?=(?:SECTION|Section|PART|Part)\b)")      # खण्ड-A / SECTION-A
_ONLY_LABEL = re.compile(r"(?:Q\W{0,2})?(?:\d{1,2}\s*[.)]\s*)?(?:[(\[]\s*[a-j]\s*[)\]]\s*)?(?:[(\[]\s*[ivx]+\s*[)\]])?(?<=\S)")


def _second_language(text):
    """A paper answered in writing prints every part in Hindi and then the same in English. The Hindi lines go, and the formulas between them; number and letter stay."""
    hindi = lambda t: len(re.findall(r"[\u0900-\u0d7f]", t))
    if hindi(text) < 30 or hindi(text) < 0.05 * len(text):
        return text
    out, foreign, drawing = [], False, False
    for line in text.split("\n"):
        words = re.sub(r"\$[^$]*\$|\\[A-Za-z]+", " ", line)
        english = re.findall(r"[A-Za-z]{2,}", _INDIC.sub(" ", words))
        if line.strip() == "[figure]":                            # it stands between the two versions: it goes behind the English one
            drawing = True
            continue
        if hindi(words) > 1 and (len(english) < 4 or hindi(words) > 2 * len("".join(english))):
            if drawing and not foreign:
                out.append("[figure]"); drawing = False
            line, foreign = _LABEL.match(line)[0].strip(), True
            if not line:
                continue
        elif len(english) > 1 or english and not foreign:
            line, foreign = _INDIC.sub(" ", line) if hindi(words) > 1 else line, False
        elif foreign and line.strip():
            continue                                              # a formula of the Hindi version
        elif drawing and not foreign and re.match(r"\s*(?:Q\W{0,2})?(?:\d{1,2}\s*[.)]\s*)?[(\[]\s*[a-j]\s*[)\]]", line):
            out.append("[figure]"); drawing = False               # the next part begins, in English
        out.append(line)
    out += ["[figure]"] if drawing else []
    text, held_back = "", []                                      # labels of Hindi lines, until it is clear whether the English version prints them again
    letter = re.compile(r"[(\[]\s*[a-j]\s*[)\]]|\d")
    for i, line in enumerate(out):
        label = line.strip()
        if label and _ONLY_LABEL.fullmatch(label):
            roman = re.search(r"[(\[]\s*[ivx]+\s*[)\]]\Z", label)
            ahead = next((k for k in range(i + 1, len(out)) if _ONLY_LABEL.fullmatch(out[k].strip() or " ") and letter.match(out[k].strip())), len(out))
            again = lambda x: any(l.strip().startswith(x) and len(l.strip()) > len(x) for l in out[i + 1: ahead])
            if again(label):
                continue
            if roman and again(roman[0]):
                label = label[:roman.start()].strip()
            held_back += [label] if label else []
        elif label or not held_back:
            text += " ".join([*held_back, line.strip() if held_back else line]) + "\n"
            held_back = []
    return text + re.sub(r"\s*[(\[]\s*[ivx]+\s*[)\]]\Z", "", "".join(held_back[:1])) + "\n"      # the English version stands on the next page, with (i), (ii) or (a), (b) of its own


_TABLE_TAG = re.compile(r"<(/?)(table|tr|td|th)\b[^>]*>", re.I)
_WORDS_IN = lambda cell: re.sub(r"<[^>]*>", " ", cell).split()


def from_layout(text):
    """The same in HTML, as a plain reading of the whole page brings it: <td>14</td><td>question, with tables of its own</td><td>1</td>."""
    found, depth, rows, cell = [], 0, [], None
    for m in _TABLE_TAG.finditer(text):
        close, tag = m[1] == "/", m[2].lower()
        if tag == "table":
            depth += -1 if close else 1
            if not close and depth == 1:
                start, rows, cell = m.start(), [], None
            if close and depth == 0:
                found.append((start, m.end(), rows))
            depth = max(depth, 0)
        elif depth == 1 and tag == "tr" and not close:
            rows.append([])
        elif depth == 1 and tag != "tr" and rows:
            if not close:
                cell = m.end()
            elif cell is not None:
                rows[-1].append(text[cell:m.start()]); cell = None
    for start, end, rows in reversed(found):
        number = lambda r: re.fullmatch(r"\W*(?:Q\W{0,2})?(\d{1,3})\W*", " ".join(_WORDS_IN(r[0]))) if len(r) > 1 and len(_WORDS_IN(r[1])) > 3 else None
        marks = lambda r: len(r) > 2 and re.fullmatch(r"\W*\d{1,2}(?:\s*[x×+]\s*\d+)*\W*", " ".join(_WORDS_IN(r[-1])))
        asked = [r for r in rows if number(r)]
        if not asked or 2 * (end - start) < len(text) and sum(bool(marks(r)) for r in asked) < 2:      # a table that belongs to a question
            continue
        lines = []
        for r in rows:
            n, cells = number(r), [c.strip() for c in r if _WORDS_IN(c) or "<img" in c]
            if len(cells) > 1 and marks(r):
                cells.pop()
            lines.append(f"{n[1]}. " + "\n".join(cells[1:]) if n else "\n".join(cells))
        text = text[:start] + "\n\n" + "\n\n".join(lines) + "\n\n" + text[end:]
    return text


_LABEL_IN_MATH = re.compile(r"\(\s*(?:\\(?:text|mathrm|mathbf)\s*\{\s*)?([A-D])\s*\}?\s*\)")


def _options_in_math(text):
    """$\\begin{aligned} (A) \\quad & x & (B) \\quad & y ... \\end{aligned}$: four options that were read as one formula."""
    def apart(m):
        inner = re.sub(r"\\(?:begin|end)\s*\{(?:aligned|align\*?|array|gathered|split|matrix|tabular)\}(?:\s*\{[lcr|\s]*\})?", " ", m[1])
        marks = list(_LABEL_IN_MATH.finditer(inner))
        if "".join(x[1] for x in marks) != "ABCD" or re.sub(r"\\q?quad|[&\s]", "", inner[:marks[0].start()]):
            return m[0]
        ends = [x.start() for x in marks[1:]] + [len(inner)]
        clean = lambda t: re.sub(r"^(?:\\q?quad|\\[,;: ]|\\\\|[&,\s])+|(?:\\q?quad|\\[,;: ]|\\\\|[&,\s])+$", "", t)
        return "\n" + "\n".join(f"({x[1]}) ${clean(inner[x.end():e])}$" for x, e in zip(marks, ends)) + "\n"
    return re.sub(r"\$([^$]*\(\s*(?:\\(?:text|mathrm|mathbf)\s*\{\s*)?A\s*\}?\s*\)[^$]*)\$", apart, text)


def _unboxed(text):
    """Some boards print the whole paper as one table: number, question, marks. Its cells are put back into lines."""
    if "|" not in text:
        return text
    text, kept = _protect(text)
    out, box = [], []
    lines = text.split("\n") + [""]
    for i, line in enumerate(lines):
        if line.strip().startswith("|") or box and not line.strip() and next((l for l in lines[i:] if l.strip()), "").strip().startswith("|"):
            box.append(line)
            continue
        if box:
            rows = [[re.sub(r"\*\*", "", c).strip() for c in l.strip().strip("|").split("|")] for l in box if l.strip() and not _RULE.fullmatch(l)]
            out += _in_lines(rows) or box
            box = []
        out.append(line)
    return _show("\n".join(out[:-1]), kept)


def _in_lines(rows):
    """The rows of a table that only holds a question paper as lines, or None when it is a real table."""
    lines, single = [], 0
    headed = bool(rows) and all(map(_HEADS.fullmatch, rows[0]))
    rows = rows[1:] if headed else rows
    if not rows:
        return [""]
    for cells in rows:
        long = max(range(len(cells)), key=lambda i: len(cells[i]))
        body = cells[long]
        number = re.fullmatch(r"(?:Q\W{0,2})?(\d{1,3})\s*[.)]?", cells[0]) if long else None
        rest = [c for i, c in enumerate(cells) if i != long and c and not (number and i == 0) and not (i == len(cells) - 1 and re.fullmatch(r"\(?\d{1,2}\)?", c))]
        single += not rest and (len(re.findall(r"[A-Za-z]{2,}", body)) > 1 or bool(re.match(r"OR$|\[figure\]|[(\[]?[a-eA-E][)\].]", body)))
        lines.append((f"{number.group(1)}. " if number else "") + " ".join(c for c in [*rest, body] if c))
    gaps = sum("" in cells for cells in rows)
    return lines if single >= 0.8 * len(rows) and (headed or len(rows) > 2 and gaps >= 0.4 * len(rows)) else None


def _without_summary(text):
    """At the end of a page Patram may add a table "Question, Options" with (a) 1 (b) 2 for questions that it has just read. Nobody printed that."""
    lines, seen, out = text.split("\n"), set(), []
    for l in lines:
        m = re.match(r"\s*\|\s*(?:Q\W{0,2})?(\d{1,3})\W*\|", l)
        if m and int(m[1]) in seen and _OPTION.search(l):
            while out and re.fullmatch(r"[\s|:-]*|\|\s*Questions?\W*\|\s*Options?\W*\|\s*", out[-1], re.I):
                out.pop()
            continue
        if n := _NUMBER.match(l):
            seen.add(int(n[1]))
        out.append(l)
    return "\n".join(out)


def _bracketed(text):
    """Options printed as A. B. C. D. get the usual form (a) (b) (c) (d), unless the letters are a list for options that follow."""
    text = re.sub(r"(?m)^(\s*A ?[.)] .+?)\s+(B ?[.)] .+?)\s+(C ?[.)] .+?)\s+(\(?D ?[.)] .+)$", r"\1\n\2\n\3\n\4", text)
    text = re.sub(r"(?m)^(\s*(A|C) ?[.)] .+?)[ \t\xa0]{2,}([BD] ?[.)] .+)$", r"\1\n\3", text)      # two to a line
    marks = list(re.finditer(r"(?m)^[ \t]*\(?([A-D]) ?[.)][ \t]+(?=\S)", text))
    number = re.compile(r"(?m)^\s*(\d{1,3})(?:\s*[.)]\s|\s+(?=[A-Z]))")
    for i in range(len(marks) - 4, -1, -1):
        run = marks[i: i + 4]
        if "".join(m.group(1) for m in run) != "ABCD" or _OPTION.search(text[run[0].end(): run[3].start()]):
            continue
        after = text[run[3].end():]
        heads = list(number.finditer(after))
        two = next((k for k, h in enumerate(heads) if int(h[1]) != k + 1), len(heads))      # List II, 1. to 4., below List I
        if two > 1 and _OPTION.search(after[heads[two - 1].end(): heads[two].start() if two < len(heads) else len(after)]):
            heads = heads[two:]
        end = min([m.start() for m in [heads[0] if heads else None, *(m for m in re.finditer(r"(?m)^.+$", after) if _SHARED.match(m[0]))] if m] or [len(after)])
        four = text[run[0].start(): run[3].end()] + after[:end]
        if len(re.findall(r"(?m)\?\W*(?:\(\d+\)\W*)?$", four)) > 1 or re.search(r"(?m)^\W*OR\W*$|\bAttempt (?:either|any)\b", four):
            continue                                               # four tasks, not four answers
        if _OPTION.search(after[:end]):                            # (a) comes after the list: A to D have to be matched
            continue
        for m in reversed(run):
            text = text[:m.start()] + f"({m.group(1).lower()}) " + text[m.end():]
    return text


def _codes_in_rows(text):
    """The answers to a matching question printed as a small table, A B C D above and (a) 2 1 3 4 below: its rows become lines."""
    if "|" not in text:
        return text
    out = []
    for l in text.split("\n"):
        cells = [c.strip() for c in l.strip().strip("|").split("|")] if "|" in l else []
        while len(cells) > 2 and not cells[0]:
            cells = cells[1:]
        m = re.fullmatch(r"[(\[]\s*([a-eA-E])\s*[)\]]", cells[0]) if len(cells) > 2 else None
        if m and all(re.fullmatch(r"[A-Za-z0-9]{0,3}", c) for c in cells[1:]) and any(cells[1:]):
            while out and "|" in out[-1] and (_RULE.fullmatch(out[-1]) or re.fullmatch(r"[\s|]*(?:[A-EP-T][\s|]*){2,5}", out[-1])):
                out.pop()
            out.append(f"({m[1].lower()}) " + " ".join(c for c in cells[1:] if c))
        else:
            out.append(l)
    return "\n".join(out)


def _table_options(stem):
    """Options printed as the last four rows of a table: A, B, C, D in the first cell."""
    lines = re.sub(r"\n\s*\n(?=[ \t]*\|)", "\n", stem.rstrip()).split("\n")
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines[-4:]]
    if len(lines) < 5 or any(len(r) < 2 or not re.fullmatch(rf"[(\[]?{x}[)\].]*", r[0], re.I) for r, x in zip(rows, "abcd")):
        return stem, {}
    above = lines[-5].strip()
    names = [c.strip() for c in above.strip("|").split("|")] if above.startswith("|") else []
    said = lambda r: "; ".join(f"{names[i]}: {c}" if len(names) == len(r) and names[i] else c for i, c in enumerate(r) if i and c)
    return "\n".join(lines[:-5] if names else lines[:-4]).strip(), {x: said(r) for r, x in zip(rows, "abcd")}


# ------------------------------------------------------------------------------------------------ papers that are answered in writing

_SUM = r"\d{1,2}(?:\s*(?:[+×x]|\\times)\s*\d{1,2})*(?:\s*=\s*\d{1,3})?"                                                           # 8, 10+10, 5×8=40
MARKS = re.compile(rf"(?:(?<=[.?!:;)\]\"'”’|$])[ \t]+|[ \t]*\n\s*|(?<=\S)[ \t]+(?=[\[(]))[\[(*$]{{0,3}}({_SUM})\s*(?:m\b|marks?\b)?[\])*$]{{0,3}}\s*\Z", re.I)
_BELOW = re.compile(r"(?:\n[ \t]*(?:\[figure\]|\|[^\n]*)?[ \t]*)+\Z")                                                         # a drawing or a table under the question
_IN_ALL = re.compile(r"\d\s*(?:[×x]|\\times)\s*\d+\s*=\s*\d+[\s)\]*.$]*\Z")                                                            # Comment on the following : 10×5=50
_EACH = re.compile(r"(\d{1,2})\s*(?:[×x]|\\times)\s*(\d{1,2})\s*=\s*(\d{1,3})[\s)\]*.$]*\Z")
_TASK = re.compile(r"\W*(?:(?:briefly|clearly|critically|also|now|hence|then)\W+)*(?:write|discuss|state|explain|describe|define|derive|distinguish|differentiate|compare|contrast|calculate|compute|"
                   r"find|determine|draw|sketch|show|prove|give|list|name|what|why|how|which|when|who|where|design|comment|examine|evaluate|analy[sz]e|illustrate|enumerate|outline|obtain|solve|suggest|"
                   r"justify|account|mention|identify|elucidate|assess|trace|bring out|answer|highlight|enunciate|establish|verify|estimate|classify|elaborate|interpret|plot|construct|formulate|summari[sz]e|translate)\b", re.I)
_OWN_NUMBER = r"(?m)^[ \t]*(?:Q\W{0,2}\d{1,2}\W{0,3}|\d{1,2}\s*[.)]\s*)(?=\(\s*[a-h]\s*\)\s*(?:\S|\Z))"                              # 1.(b) and 1.(c), each with the number of its question


def _said(text):
    """The number of real words, without formulas and their commands."""
    return len(re.findall(r"[^\W\d_]{2,}", re.sub(r"\$[^$]*\$|\\[A-Za-z]+|<[^>]*>", " ", text)))


def _find_marks(text, least):
    end = _BELOW.search(text)
    m = MARKS.search(text[:end.start()] if end else text)
    return m if m and _said(text[:m.start()]) >= least else None


def worth(text, least=4):
    """The marks printed behind a question or a part of it, or None: '... control of soil erosion. 8'."""
    m = _find_marks(text, least)
    return m[1].replace("\\times", "×") if m else None


def say_marks(text, least=1):
    """'... control of soil erosion. 8' becomes '... (8 marks)', also when a drawing or a table follows."""
    text = re.sub(r"(?<=[.?:;)$])\s+(\d{1,2})[ \t]*(?=\n\s*\((?:ii|iii|iv|v|vi|vii)\))", r" (\1 marks)", text)      # the marks of (i), before (ii)
    m, n = _find_marks(text, least), worth(text, least)
    return f"{text[:m.start()]} ({n} mark{'s' * (n != '1')}){text[m.end():]}" if m else text


def in_writing(text):
    """Is this a page of questions to be answered in writing? Their parts (a), (b), (c) end with the marks they are worth, or carry the number of the question."""
    marks = [m.start() for m in _OPTION.finditer(text)]
    parts = [p for a, b in zip(marks, marks[1:] + [len(text)]) if len((p := re.sub(_OWN_NUMBER, "", _next_question(text[a:b]))).split()) > 4]
    marked, numbers = sum(worth(p) is not None for p in parts), [re.search(r"\d+", m)[0] for m in re.findall(_OWN_NUMBER, text)]
    return marked > 1 and marked >= 0.4 * len(parts) or len(set(numbers)) < len(numbers)


def _next_question(part):
    """The words of a part, without the question that follows it."""
    lines = part.split("\n")
    end = next((i for i, l in enumerate(lines) if i and (_NUMBER.match(l) and not re.fullmatch(r"\W*\d{1,2}\W*", l) or _SECTION.match(l))), len(lines))
    return "\n".join(lines[:end])


_ANSWER_ALL = re.compile(r"(?i)\b(?:answer|attempt|solve|write|comment|explain)\b[^.?]{0,40}\b(?:following|parts?|questions?)\b")


def _are_tasks(stem, options, written):
    """(a) to (e) can be answers to choose from, or parts of a question that is answered in writing: 'Q1. (a) Write a short note on ... 8 (b) Discuss ... 8'."""
    said = [v for v in options.values() if v.strip()]
    long = [v for v in said if _said(v) > 3]
    if written and len(long) > 1 and _ANSWER_ALL.search(stem):
        return True                                               # 'Answer all of the following :'
    if written and len(said) > 1 and all(worth(v, 1) is not None for v in said):
        return True                                               # '(a) What is a weir ? 5': short, but with its marks
    each = _EACH.search(stem)
    if each and re.search(r"(?i)\b(?:following|each|any|parts?|notes?|comment)\b", stem) and len(said) in (int(each[1]), int(each[2])) and int(each[1]) * int(each[2]) == int(each[3]):
        return True                                               # 'Write notes on the following : 10×5=50', and five short parts
    if len(said) < 2 or len(long) < 0.6 * len(said):
        return False
    marked, asked = sum(worth(v) is not None for v in long), sum(bool(_TASK.match(v) or re.search(r"\?\W*(?:\d+\W*)?\Z", v)) for v in long)
    if marked > 1 and marked >= 0.4 * len(said) or _IN_ALL.search(stem):
        return True
    return written and (marked > 0 or not stem.strip() or asked >= 0.6 * len(said))


def _protect(text):
    """Hide formulas while the text is cut, so that brackets inside them are not taken for labels."""
    kept = []

    def hide(m):
        kept.append(m.group(0))
        return f"\ue000{len(kept) - 1}\ue001"
    return re.sub(r"\$[^$\n]+\$", hide, text), kept


_ORDER = re.compile(r"\W*[P-T](?:\s*[P-T]){2,4}\W*")              # an option of such a question: S Q P R
_NAMES = re.compile(r"\s*(?:(?:[(\[][P-T][)\]]|[P-T])(?:\s+|$)){1,5}")


def lettered(text):
    """Parts of a sentence that have to be put in order carry their letters P, Q, R, S beneath them, row by row. An ear cannot
    tell which letter is below which part, so every letter is moved in front of its own: [P] first part [Q] next part."""
    if not all(re.search(rf"\b{n}\b", text) for n in "PQR"):
        return text
    lines = []
    for line in text.split("\n"):
        names = re.findall(r"[P-T]", line) if _NAMES.fullmatch(line) else []
        parts = re.split(r"\s{2,}", lines[-1].strip()) if names and lines else []
        if names and len(parts) == len(names):
            lines[-1] = "  ".join(f"{t} ({n})" for t, n in zip(parts, names))
        else:
            lines.append(line)
    new = "\n".join(lines)
    marks = list(re.finditer(r"[(\[]([P-T])[)\]]", new))
    if "".join(m.group(1) for m in marks) not in ("PQR", "PQRS", "PQRST"):
        return text
    start = new.rfind("\n", 0, marks[0].start()) + 1
    ends = [start] + [m.end() for m in marks]
    parts = [" ".join(new[a: m.start()].split()) for a, m in zip(ends, marks)]
    rest = new[ends[-1]:]
    if not all(parts) or rest.strip() and not rest.startswith("\n"):
        return text                                               # the letters stand in front already
    return new[:start] + " ".join(f"[{m.group(1)}] {t}" for m, t in zip(marks, parts)) + rest


def one_form(text, others):
    """The same words, in one reading with the letters in front of their parts and in another with "(R) (S)" below two of them: the first one counts for both."""
    words = lambda t: re.sub(r"[(\[][P-T][)\]]", " ", t).split()
    lead = next((t for t in [text, *others] if re.search(r"(?m)^\[P\] .+ \[Q\] .+ \[R\] ", t)), None)
    return lead if lead and text != lead and words(text) == words(lead) else text


def _show(text, kept):
    return re.sub("\ue000(\\d+)\ue001", lambda m: kept[int(m.group(1))], text)


def _closing(text, label, names):
    """Complete runs of labels with which a question ends: a number, directions or nothing at all comes next."""
    out, run = [], []
    for m in label.finditer(text):
        x = m.group(1).lower()
        if x == names[0]:
            run = [m]
        elif run and x == names[min(len(run), 4)]:
            run.append(m)
        if len(run) >= 4:
            after = next((l for l in text[m.end():].split("\n")[1:] if l.strip()), "")
            if not after or _NUMBER.match(after) or _SHARED.match(after):
                out.append(run); run = []
    return out


def _digits_to_letters(text):
    """Some boards print the options as (1) to (4), and use (a) to (d) for the statements above them. Then the options get
    their letters here, and the letters of the statements are put aside. Returns the text and whether this was so."""
    runs = _closing(text, _DIGIT, "12345")
    if len(runs) <= len(_closing(text, _OPTION, "abcde")):
        return text, False
    marks = {m.start(): m for run in runs for m in run}
    out, at = [], 0
    for m in sorted([*marks.values(), *_OPTION.finditer(text)], key=lambda m: m.start()):
        out.append(text[at: m.start()])
        out.append(f"({LETTERS[int(m.group(1)) - 1]}) " if m.start() in marks else re.sub(r"[)\]]", "\ue011", re.sub(r"[(\[]", "\ue010", m.group(0))))
        at = m.end()
    return "".join(out) + text[at:], True


def split_options(body: str, least: int = 2):
    """'stem (a) .. (b) .. (c) .. (d) ..' to (stem, {a..d}). The labels must come in order. A fifth option has to open a line."""
    marks = [(m.start(), m.end(), m.group(1).lower()) for m in _OPTION.finditer(body)]
    best = None
    # the last complete run a b c d wins: a stem may mention (a) and (b) too
    for i in range(len(marks) - 1, -1, -1):
        if marks[i][2] != "a":
            continue
        run = [marks[i]]
        for m in marks[i + 1:]:
            if len(run) < 4 and m[2] == LETTERS[len(run)]:
                run.append(m)
            elif len(run) == 4 and m[2] == "e" and body[: m[0]].rstrip(" \t").endswith("\n"):
                run.append(m)
        if best is None or len(run) > len(best):
            best = run
        if len(run) >= 4:
            break
    if best and len(best) < 4 and re.search(r"(?m)^\W*OR\W*$", body[best[0][0]: best[-1][0]]):      # (A) ... OR (B) ...: one of two tasks
        return body.strip(), {}
    if not best or len(best) < least or least < 2 and len(best) < 4 and body[:best[0][0]].strip(" ") and not body[:best[0][0]].rstrip(" ").endswith("\n"):
        return body.strip(), {}
    opts = {}
    for k, (a, b, lab) in enumerate(best):
        end = best[k + 1][0] if k + 1 < len(best) else len(body)
        opts[lab] = body[b:end].strip()
    return body[: best[0][0]].strip(), opts


def split_questions(text, first: int | None = None, least: int = 2, written: bool = False) -> list[dict]:
    """Questions of one page in order: {"n", "before", "text", "options"}. A question that began on the
    page before comes out with n = None. `text` is one text, or a list with one text for each column.
    `first` is the number the page should start with, when it is known. A question whose number was not
    read gets the number that the order on the page gives, and "counted": True. `written` says that the questions
    of this page are known to be answered in writing: (a), (b), (c) are their parts, not options."""
    columns = [_bracketed(_ANGLED.sub(r"\1. ", _codes_in_rows(_without_summary(_unboxed((_second_language if written or in_writing(t) else _in_english)(_TALK.sub("", _options_in_math(_TWO_HEADINGS.sub("", tidy_markup(from_layout(t))))))))))) for t in ([text] if isinstance(text, str) else text)]
    columns = [re.sub(r"\n\s*(?:\d{1,3} ?/ ?\d{1,3}|[Pp]age \d+(?: of \d+)?|P\. ?T\. ?O\.?)\s*$", "", t).strip("\n") for t in columns]      # the foot of the page
    written = written or in_writing("\n".join(columns))
    text, kept = _protect("\n".join(columns))
    text, digits = (text, False) if written else _digits_to_letters(text)
    lines = text.split("\n")
    # candidate numbers: a run that goes up by one and is as long as possible; statement numbers restart at 1
    cand = [(i, int(m.group(1))) for i, l in enumerate(lines) if (m := _NUMBER.match(l))]
    chain, counted = _chain(cand, lines, first, [len(c.split("\n")) for c in columns], written)
    if len(chain) < 2:                                            # perhaps this board prints its numbers without a dot
        words_at = lambda i: len(lines[i].split()) if not _ALONE.match(lines[i]) else next((len(l.split()) for l in lines[i + 1:] if l.strip()), 0)
        bare = [(i, int(m.group(1))) for i, l in enumerate(lines) if (m := _NUMBER.match(l) or _BARE.match(l) or words_at(i) > 3 and _ALONE.match(l))]
        run = _best_chain(bare, lines, first, written)
        chain = run if len(run) > len(chain) and (len(run) > 1 or run[0][1] > 4 and words_at(run[0][0]) > 3 + (not _ALONE.match(lines[run[0][0]]))) else chain
    out = []
    starts = [i for i, _ in chain] + [len(lines)]
    head = "\n".join(lines[: starts[0]]).strip() if chain else "\n".join(lines).strip()
    carry = ""
    if head:
        body, shared = ("", head) if chain and _SHARED.match(head) and not _OPTION.match(head) else _cut_shared(head, had_options=bool(_OPTION.search(head)))      # a page that begins with directions
        if _OPTION.search(body) or not shared and not chain:
            stem, opts = split_options(body, least)
            stem, opts = (stem, opts) if opts or written else _table_options(stem)
            tasks = _are_tasks(_show(stem, kept), {o: _show(v, kept) for o, v in opts.items()}, written)
            stem, opts = (body.strip(), {}) if tasks else (stem, opts)
            out.append({"n": None, "before": "", "text": stem, "options": opts, **({"written": True} if tasks else {})})
            carry = shared
        else:
            carry = head
    for k, (i, n) in enumerate(chain):
        number = _NUMBER.match(lines[i]) or _BARE.match(lines[i]) or _ALONE.match(lines[i])
        body = "\n".join([lines[i][number.end() if number else 0:]] + lines[i + 1: starts[k + 1]]).strip()
        body, shared = _cut_shared(body, had_options=True)
        own = _FOR_BLIND.search(body)                             # the paper prints another version of this question for them
        body = body[own.end():].strip() if own and len(body) - own.end() > 20 else body
        body, again = re.subn(_OWN_NUMBER, "", body) if written else (body, 0)      # '6.(b)' after '6.(a)'
        body = re.sub(r"(?m)(?<=\n)[ \t]*\(\s*[a-h]\s*\)\s*(?=\(\s*(?:ii|iii|iv|v|vi)\s*\))", "", body) if again else body      # '6.(a)(ii)' after '6.(a)(i)'
        stem, opts = split_options(body, least)
        stem, opts = (stem, opts) if opts or written else _table_options(stem)
        tasks = bool(again) or _are_tasks(_show(stem, kept), {o: _show(v, kept) for o, v in opts.items()}, written)
        stem, opts = (body.strip(), {}) if tasks else (stem, opts)
        out.append({"n": n, "before": carry, "text": stem, "options": opts, **({"written": True} if tasks else {}), **({"counted": True} if i in counted else {}), **({"version": "for visually impaired candidates"} if own else {})})
        carry = shared
    if carry and out:
        out.append({"n": None, "before": carry, "text": "", "options": {}})
    show = lambda t: re.sub(NEW_STRIP + r"\s*", "", _show(t, kept)).replace("\ue010", "(").replace("\ue011", ")")
    for q in out:
        q["before"], q["text"] = show(q["before"]), show(q["text"])
        q["options"] = {o: show(v).strip() for o, v in q["options"].items()}
        if sum(bool(_ORDER.fullmatch(v)) for v in q["options"].values()) > 1:
            q["text"] = lettered(q["text"])
        if digits:
            q["labels"] = "12345"
    written = written or any(q.get("written") for q in out)
    for q in out:
        if written and not q["options"]:
            q["written"] = True
    in_words = [q for q in out if q.get("written") and q["text"]]
    if in_words:
        from .parts import marks_home
        marks_home(in_words)
    return out


def _chain(cand, lines, first, sizes, written=False):
    """The lines where questions begin, with their numbers: [(line, number)], and the lines whose number was counted, not read."""
    chain, counted, at = [], set(), 0
    whole = _best_chain(cand, lines, first, written)
    for size in sizes:
        part = _best_chain([c for c in cand if at <= c[0] < at + size], lines, first if not chain else None, written) if len(sizes) > 1 else whole
        at += size
        if chain and part and not chain[-1][1] < part[0][1] <= chain[-1][1] + 3 and len(part) + len(chain) > len(whole):
            # the numbers of the second column do not go on from the first: they were cut off in the picture, or made up
            part = [(i, chain[-1][1] + 1 + k) for k, (i, _) in enumerate(part)]
            counted |= {i for i, _ in part}
        chain += [p for p in part if not chain or p[1] > chain[-1][1]]
    if _score(chain) < _score(whole):
        chain, counted = whole, set()
    # four options, more text, and again four options: a question without a number stands in between
    out, numbers = [], dict(cand)
    for k, (i, n) in enumerate(chain):
        out.append((i, n))
        end, after = chain[k + 1] if k + 1 < len(chain) else (len(lines), n + 3)
        for j in _second_starts(lines, i, end) if not written else ():
            if n < numbers.get(j, 0) < (after if k + 1 < len(chain) else n + 9):
                n = numbers[j]; out.append((j, n))                # it has a number, only the ones before it were left out
            elif n + 1 < after:
                n += 1; out.append((j, n)); counted.add(j)
    return out, counted


def _score(chain):
    """Statements are numbered 1, 2, 3 in question after question; a run that starts higher can only be questions."""
    return len(chain) + (1.5 if chain and chain[-1][1] > 9 else 0)


def _second_starts(lines, begin, end):
    """Lines after a complete set of options at which another question with a complete set begins."""
    out, seen, last = [], "", None
    for i in range(begin, end):
        for m in _OPTION.finditer(lines[i]):
            o = m.group(1).lower()
            if len(seen) < 4 and o == LETTERS[len(seen)]:
                seen += o
                last = i
            elif len(seen) == 4 and o == "e":
                last = i
            elif len(seen) == 4 and o == "a":                     # a new set: its question began after the last (d)
                between = [j for j in range(last + 1, i) if lines[j].strip()]
                if between and not _SHARED.match(lines[between[0]]) and not _FOR_BLIND.match(lines[between[0]]) and len(" ".join(lines[j] for j in between).split()) >= 3:
                    out.append(between[0])
                seen, last = "a", i
    if len(seen) < 4 and out:
        out.pop()
    return out


def _best_chain(cand, lines, first, written=False):
    """Longest run n, n+1, n+2 ... in which every step has the options of the question before it in between."""
    def labels(i, j):
        return [m.group(1).lower() for m in _OPTION.finditer("\n".join(lines[i:j]))]

    def options_between(i, j):
        return len(set(labels(i, j)))
    without = written or not labels(0, len(lines))      # a page without any options: questions to be answered in words or numbers
    best = []
    for s, (i0, n0) in enumerate(cand):
        if first is not None and n0 != first or without and _inside([n for _, n in cand[:s]], n0):
            continue
        chain = [(i0, n0)]
        for i, n in cand[s + 1:]:
            if n == chain[-1][1] + 1 and (options_between(chain[-1][0], i) >= 2 or n > 9 or without):
                chain.append((i, n))
            elif chain[-1][1] + 1 < n <= chain[-1][1] + 3 and n > 9 and len(labels(chain[-1][0], i)) >= 4 * (n - chain[-1][1]) - 2:
                chain.append((i, n))                    # a number that was not read: go on after the gap
            elif chain[-1][1] + 1 < n <= chain[-1][1] + 9 and n > 9 and options_between(chain[-1][0], i) >= 4 and not any(chain[-1][1] < later < n for _, later in cand[s + 1:]):
                chain.append((i, n))                    # questions in between were left out
        if not best or _score(chain) > best[0]:
            best = (_score(chain), chain)
    return best[1] if best else []


def _inside(earlier, n):
    """Is a run that starts with n a list inside a question? The numbers before it are higher, and did not start at 1 either."""
    low = max(earlier, default=0)
    if n > low:
        return False
    while low - 1 in earlier:
        low -= 1
    return low > 1


NEW_STRIP = "\ue020"                # put in front of a strip of the page that has no question number of its own: it does not go on with the option above it


def _cut_shared(body, had_options):
    """Directions or a passage printed after option (d) belong to the questions that follow."""
    lines = body.split("\n")
    seen = 0
    for i, l in enumerate(lines):
        seen += len(_OPTION.findall(l))
        if i > 0 and (seen >= 4 and (l.startswith(NEW_STRIP) or _SHARED.match(l)) and not _OPTION.match(l) or _SECTION.match(l)):
            return "\n".join(lines[:i]).strip(), "\n".join(lines[i:]).strip()
    return body, ""


def shared_from(segment: str) -> int | None:
    """Where, in the raw text of one question, the directions or the passage for the next question begin."""
    at, seen = 0, 0
    for line in segment.split("\n"):
        seen += len(_OPTION.findall(line))
        if seen >= 4 and at and _SHARED.match(line) and not _OPTION.match(line):
            return at
        at += len(line) + 1
    return None


def after_instructions(text: str) -> int:
    """How much of the text of the first page is said to the candidates before the first question. Everything, when no question follows."""
    marks, at = [], 0
    whole, text = text, _TABLE_TAG.sub(lambda m: "\n" + " " * (len(m[0]) - 1), text)      # questions in a table: every cell a line, at the place where it stands
    for line in text.split("\n"):
        m = _NUMBER.match(line)
        if m and not (marks and marks[-1][1] == int(m.group(1)) and re.match(_OWN_NUMBER, line)):      # 1.(b) after 1.(a) is the same question
            marks.append((at, int(m.group(1))))
        at += len(line) + 1
    head = lambda end: text[:end]
    for k in range(1, len(marks)):                                # the numbers begin again: these are the questions
        if marks[k][1] <= marks[0][1] and k >= 2 and not _OPTION.search(head(marks[k][0])) and _RULES_OF_EXAM.search(head(marks[k][0])):
            return _whole_table(whole, marks[k][0])
    if marks and any(q.get("written") for q in split_questions(whole)):
        lines = text[: marks[0][0]].rstrip().split("\n")
        return _whole_table(whole, marks[0][0]) if not _SECTION.match(lines[-1]) else len("\n".join(lines[:-1]))
    if len(_OPTION.findall(text)) >= 4 or not _RULES_OF_EXAM.search(text):
        return 0
    rules = len(_RULES_OF_EXAM.findall(text))
    return len(text) if rules >= max(3, len(marks) // 2) else 0


def _whole_table(text, at):
    """A place inside a table: the table is not cut in two."""
    start = text.rfind("<table", 0, at)
    return start if start >= 0 and "</table>" not in text[start:at] else at


def tail(text: str) -> str:
    """The directions or the passage at the end of a reading, which belong to a question that is not in it."""
    found = split_questions(text)
    last = found[-1] if found else None
    return last["before"] if last and last["n"] is None and not last["options"] and not last["text"] else ""
