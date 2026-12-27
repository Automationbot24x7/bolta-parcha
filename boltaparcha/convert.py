"""From page pictures to checked questions.

  1  sort the pages, straighten them, find the columns and the questions (no model)
  2  Patram reads the questions of each English page, column by column, in the form we ask for;
     and once more the page as a whole, with nothing but the plain sentence of its own examples (where Hindi and
     English share the page, with one sentence that leaves out the Hindi)
  3  Patram takes only the numbers and formulas out of the Hindi page that carries the same questions
  4  checks without a model: the two readings against each other, Hindi against English, formulas that do not
     close, missing options or statements, and print that nobody read (the ink of each question is measured
     and laid against the words)
  5  every doubtful question or passage, and every place where the model hesitated, is cut out, enlarged and
     read again; the readings vote place by place
  6  what still does not agree is marked, and the student will hear which part is not sure. A question whose readings have
     nothing in common is not shown at all: a model that cannot read a page makes up questions that sound right
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

from . import prompts as P
from .bare import bare, bare_option
from .check import OPTIONS, PARTS, against_twin, closest_row, confirmed_by_twin, oddities, parse_numbers, part, with_part
from .coverage import crowded, full_line, unit_of, unread
from .gaps import ended, joined, left_out, middle, only_there, taken_up, unlooped
from .parts import settle_parts, with_drawings_of, with_marks_of
from .places import above, in_words, marks_of, on_twin, places_of, runs_on
from .readings import Look, Readings, drive
from .settle import alike, held, settle
from .split import after_instructions, from_layout, in_writing, one_form, shared_from, split_questions, tail, without_foot


@dataclass(frozen=True)
class Plan:
    """What the converter does. The evaluation switches the steps on one by one."""
    name: str = "full"
    prompt: str = "select"        # "plain": one general sentence; "select": what to read, how, and what to leave out
    area: str = "column"          # "page" or "column": what the model gets to see at once
    twice: bool = True            # read the whole page a second time, in another way, and compare
    hindi: bool = True            # check numbers and formulas against the Hindi page
    count_print: bool = True      # look for print that nobody read
    look_again: str = "doubts"    # "no", "doubts", "all"
    hesitation: bool = True       # treat a token the model was not sure about as a doubt
    figures: bool = True          # describe drawings
    warn: bool = True             # tell the student what is not sure
    side: int = 0                 # enlarge the first look so that its shorter side has this many pixels
    close_side: int = 1000        # the same for a close look


_FIRST = dict(twice=False, hindi=False, count_print=False, look_again="no", hesitation=False, figures=False, warn=False)
STEPS = [Plan("plain", prompt="plain", area="page", **_FIRST),
         Plan("columns", prompt="plain", **_FIRST),
         Plan("select", **_FIRST),
         Plan("hindi", twice=False, count_print=False, look_again="no", hesitation=False, figures=False),
         Plan("print", twice=False, look_again="no", hesitation=False, figures=False),
         Plan("twice", look_again="no", hesitation=False, figures=False),
         Plan("full")]

UNREAD, DIFFER, HESITATED = "something printed here was not read", "the readings differ", "the model hesitated"
OTHERWISE = "the second reading of the page has something else"
ALONE = "the second reading of the page does not have this question"
NO_OPTIONS = "the second reading of the page has no options here"
COARSE, SMALL = "the print of this page is very coarse", 14      # height of a line of print in pixels of the scan: below it even three looks agree on wrong digits
TOO_SMALL = 9                                                     # and below this one nothing at all was read right (eval/copies.py): such a page is not read
EQUAL = "two options are the same"
APART, CROWDED = "the readings have nothing in common", "there are more words than print"      # such a question is not shown
OWN = PARTS[1:]                   # the parts that stand below the number of a question; "before" stands above it


@dataclass
class Page:
    name: str
    twin: str | None = None       # name of the Hindi page with the same questions
    both: bool = False            # every question stands on this page in Hindi and in English
    first: bool = False           # the first page of a paper: it may begin with instructions, or hold nothing else
    written: bool = False         # the rest of the paper is answered in writing

    def ask(self, prompt):
        return prompt + (P.BOTH if self.both else "") + (P.FIRST if self.first and prompt in (P.TEXT_PAGE, P.TEXT_COLUMN) else "")


def read_page(page: Page, plan: Plan, readings: Readings):
    """The flow of one page (see readings.drive). Returns {"questions": [...]}."""
    geometry = readings.geometry(page.name)
    height = print_height(geometry)
    if plan.count_print and plan.warn and height < TOO_SMALL:
        return {"questions": [], "height": height}
    coarse = plan.count_print and height < SMALL
    if page.both:                                         # the words of one language cannot be laid against the ink of two
        plan = replace(plan, count_print=False)
    boxes = _views(geometry) if plan.area == "column" else [None]
    ask = P.PLAIN if plan.prompt == "plain" else page.ask(P.TEXT_PAGE if boxes == [None] else P.TEXT_COLUMN)
    whole = [Look(page.name, P.PLAIN_ENGLISH if page.both else P.PLAIN, _half(page, geometry), plan.side)] if plan.twice else []
    first_look = yield [Look(page.name, ask, b, plan.side) for b in boxes] + whole
    first_look, plain = first_look[:len(boxes)], first_look[len(boxes):]
    written = page.written or any(in_writing(a["text"]) for a in [*first_look, *plain]) or _in_words(plain)      # parts to be answered in writing, or options? Both readings follow one answer
    none = not page.first and bool(plain) and any(_NO_CHOICE.search(a["text"]) for a in first_look) and not split_questions([a["text"] for a in first_look]) and len(split_questions(plain[0]["text"])) > 1
    written = written or none                                     # the model itself says that this page has no questions with options, and the plain reading shows questions
    led = written and boxes == [None] and bool(plain) and (page.written or none or _in_words(plain))
    if led:                                                       # asked for questions with options, the model gives the parts numbers of their own and skips some: here the plain reading leads
        first_look, plain, ask = [{**a, "text": (t := without_foot(a["text"], True)), "low": [x for x in a.get("low") or [] if x[0] < len(t)]} for a in plain], first_look, whole[0].prompt
    second = _second(page, plain, written)
    again = plan.look_again != "no"
    if again and not all(map(ended, first_look)):
        first_look = yield from _in_halves(page, plan, ask, boxes, geometry, first_look)
    if page.first:
        first_look, geometry = _without_instructions(first_look, geometry)
    texts = [a["text"] for a in first_look]
    questions = _split(texts, written)
    geometry = _one_mark_each(first_look, geometry) if written else geometry
    if led and not page.first and questions and questions[0]["n"] is None and questions[0]["text"].strip():
        questions[0]["n"], geometry = 0, _with_head(geometry, len(questions))      # parts of a question from the page before: read twice and compared like the others
    if page.first and not any(q["n"] is not None for q in questions):
        return {"questions": []}
    if plan.prompt == "plain":
        return _finish(questions, plan)
    if 2 * len(geometry["spots"]) < sum(q["n"] is not None for q in questions):
        geometry = {k: v for k, v in geometry.items() if k != "lines"} | {"spots": []}      # the numbers of this board were not found in the print: nothing to measure by
        plan = replace(plan, count_print=False)
    places = places_of(questions, first_look, boxes, geometry)

    # print above the first question of a column that nobody read: a passage, or the options of the question before it
    if plan.count_print and again:
        for c, box in _unread_heads(questions, places, geometry):
            text = yield from _alone(page, box, plan.close_side)
            text = text[after_instructions(text):] if page.first else text
            if alike(text, " ".join([questions[0]["text"], *questions[0]["options"].values()][:1 + 4 * bool(split_questions(text)[0]["options"])] if questions and text.strip() else [])) > 0.8:
                continue                                          # the first question itself, whose number stands elsewhere
            texts[c if len(texts) > 1 else 0] = text + "\n" + texts[c if len(texts) > 1 else 0]
            questions = _split(texts, written)
            places = places_of(questions, first_look, boxes, geometry)
    # whole questions that were left out
    late = []
    if plan.count_print and again:
        for hole in left_out(questions, places, geometry):
            answers = yield [Look(page.name, page.ask(P.TEXT_COLUMN), box, plan.close_side) for _, box in hole["areas"]]
            found = taken_up(questions, hole, answers)
            late += found
    second, late = _paired(questions, second), late + _numbered_by(questions, second, texts)
    if led:                                                       # what the other reading numbered anew is no second reading of the question with that number
        mine = {q["n"]: _all_of(q) for q in questions}
        second = {n: s for n, s in second.items() if n in mine and max(held(_all_of(s), mine[n]), held(mine[n], _all_of(s))) > 0.6}
    late += only_there(questions, second, places)
    questions = _end_from_before(page, questions, second) + questions
    if late:
        for n, c in late:                                         # so that places_of knows their column
            first_look[c if len(first_look) > 1 else 0] = {**first_look[c if len(first_look) > 1 else 0], "text": first_look[c if len(first_look) > 1 else 0]["text"] + f"\n{n}."}
        late = [n for n, _ in late]
        questions = [{"doubts": [], "witness": [], "gap": False, **q} for q in questions]
        places = places_of(questions, first_look, boxes, geometry)

    # 3 the Hindi page as a witness
    twin, hindi = {}, []
    if plan.hindi and page.twin:
        hindi = [tuple(b) for b in readings.geometry(page.twin)["columns"]]
        answers = yield [Look(page.twin, P.NUMBERS, b, plan.side) for b in _views(readings.geometry(page.twin))]
        rows = [parse_numbers(a["text"]) for a in answers]
        twin = {n: r for part_ in rows for n, r in part_.items()}
        mine = {q["n"] for q in questions if q["n"] is not None}
        there = twin
        if len(mine & set(twin)) < max(1, len(mine) // 2):        # other questions, not a twin after all; or the same ones, and their numbers were misread here
            off = min(mine) - min(twin) if mine and twin else 0
            twin = {n + off: r for n, r in twin.items()} if off and len(twin) == len(mine) else {}
            twin = twin if set(twin) == mine else {}
            there = {n: n - off for n in twin}
        for q in questions:
            if q["n"] in twin:
                q.setdefault("also", []).append(there[q["n"]] if there is not twin else q["n"])
    # 4 what looks wrong
    questions, above = _without_crowd(questions, places, geometry) if plan.count_print else questions, ""
    for q in questions:
        if q.get("written") and q["n"] in second:
            q["text"] = with_drawings_of(with_marks_of(q["text"], second[q["n"]]["text"]), second[q["n"]]["text"])
        q["doubts"] += _doubts(q, twin.get(q["n"])) + _otherwise(q, second.get(q["n"]), above)
        above = " ".join(part(q, name) for name in PARTS) if q["n"] is None else ""
        if q["n"] in second and not any(second[q["n"]]["options"].values()) and q["text"].strip():      # to be answered in words or with a number: both readings say so
            q["doubts"] = [d for d in q["doubts"] if d["why"] != "the options are missing"]
        if q["n"] in second:
            q.setdefault("also", []).append(second[q["n"]].get("seen_as", q["n"]))
        if coarse and q["n"] is not None:
            q["doubts"].append({"part": "text", "why": COARSE})
        if plan.twice and q["n"] is not None and q["n"] not in second:
            q["doubts"].append({"part": "text", "why": ALONE})
        if q["n"] in late:
            q["doubts"].append({"part": "text", "why": HESITATED})
    if plan.hesitation:
        _hesitations(questions, first_look)
    if plan.count_print:
        _mark_unread(questions, places, geometry)
    if not again:
        return _finish(questions, plan)

    # 5 a closer look, and a third one where the second does not settle it
    yield from _look_closer(page, plan, questions, places, geometry, twin, second, led)
    if plan.count_print:
        _mark_unread(questions, places, geometry)
    # the Hindi page once more, enlarged, where the two pages still contradict each other
    clash = [q for q in questions if any("hindi" in d for d in q["doubts"])]
    spots = on_twin([list(r) for r in rows], hindi, readings.geometry(page.twin)) if clash else {}
    clash = [q for q in clash if q["n"] in spots]
    if clash:
        answers = yield [Look(page.twin, P.NUMBERS_ONE, spots[q["n"]], plan.close_side, 1000) for q in clash]
        for q, a in zip(clash, answers):
            row = closest_row(a["text"], q)
            if row:
                still = {(p, y) for p, _, y in against_twin(q, row)}
                q["doubts"] = [d for d in q["doubts"] if "hindi" not in d or (d["part"], d["hindi"]) in still]
                q["witness"] = _more(q["witness"], "looked at the Hindi page again")
    # 6 drawings
    drawn = [q for q in questions if plan.figures and q["n"] in places and "[figure]" in q["text"] + " ".join(q["options"].values())]
    if drawn:
        answers = yield [Look(page.name, P.FIGURES, places[q["n"]].box, plan.close_side, 1200) if q.get("written") and q["text"].count("[figure]") > 1 else Look(page.name, P.FIGURE, places[q["n"]].box, plan.close_side, 600) for q in drawn]
        for q, a in zip(drawn, answers):
            if _ONLY_PRINT.match(a["text"]) and "[figure]" not in " ".join(q["options"].values()):      # no drawing there, only the question itself
                q["text"] = re.sub(r"\s*\n\s*(?=\n|$)", "", q["text"].replace("[figure]", "")).strip()
                q["doubts"].append({"part": "text", "why": "one reading saw a drawing here, and the enlarged picture shows none"})
            else:
                q["figure"] = _description(a["text"])
    questions = _once(questions)
    for q in questions:
        if q["n"] in places:
            q["place"], q["box"] = in_words(places[q["n"]], geometry), list(places[q["n"]].box)
    return _finish(questions, plan)


def print_height(geometry):
    """How many pixels a line of print is high. Long lines count more than specks of dust. Without print: no limit."""
    lines = sorted((l[1] - l[0], l[2]) for column in geometry.get("lines", []) for l in column)
    left = sum(ink for _, ink in lines) / 2
    for high, ink in lines:
        left -= ink
        if left <= 0:
            return high
    return float("inf")


def _in_halves(page, plan, ask, boxes, geometry, answers):
    """A look that ran out of room, because the column is very full or the model repeats itself, is taken again in two parts."""
    cuts = {}
    for i, (a, b) in enumerate(zip(answers, boxes)):
        b = b or (0, 0, *geometry["size"])
        y = None if ended(a) else middle(b, i, geometry)
        if y:
            cuts[i] = [(b[0], b[1], b[2], y), (b[0], y, b[2], b[3])]
    parts = iter((yield [Look(page.name, ask, b, plan.side) for i in cuts for b in cuts[i]])) if cuts else iter(())
    return [joined([next(parts), next(parts)]) if i in cuts else a if ended(a) else joined([a]) for i, a in enumerate(answers)]


def _without_instructions(answers, geometry):
    """The first page: what is said to the candidates is not a question, and neither are its numbered points."""
    out, cut = [], False
    for a in answers:
        k = after_instructions(a["text"])
        cut = cut or k > 0
        out.append({**a, "text": a["text"][k:], "low": [[at - k, *rest] for at, *rest in a.get("low") or [] if at >= k]} if k else a)
    n = sum(q["n"] is not None for q in split_questions([a["text"] for a in out]))
    if cut or 0 < n < len(geometry["spots"]):                     # the marks and the print of the instructions do not count either
        spots = geometry["spots"][-n:] if n else []
        top = {c: min(s[2] for s in spots if s[0] == c) for c in {s[0] for s in spots}}
        geometry = {**geometry, "spots": spots, "lines": [[l for l in lines if c not in top or l[1] > top[c]] for c, lines in enumerate(geometry["lines"])] if "lines" in geometry else []}
        if not spots or "lines" not in geometry:
            geometry = {k: v for k, v in geometry.items() if k != "lines"}
    return out, geometry


_NO_CHOICE = re.compile(r"(?i)\b(?:no|not)\b[^.\n]{0,40}\bmultiple[ \u2010-\u2015-]?choice")


def _in_words(answers):
    """Nothing but questions that are answered in writing?"""
    found = [q for a in answers for q in split_questions(a["text"]) if q["n"] is not None or q["text"].strip()]
    return any(q.get("written") for q in found) and not any(len(q["options"]) > 2 for q in found)


def _one_mark_each(answers, geometry):
    """1.(a), 1.(b), 1.(c): where a paper prints the number of the question before each of its parts, the first of these marks stands for the question."""
    rows = [int(n) for a in answers for n in re.findall(r"(?m)^\W{0,4}(\d{1,3})\s*[.)](?!\d)", a["text"])]
    if len(set(rows)) == len(rows):
        return geometry
    if len(rows) != len(geometry["spots"]):                       # some of the marks were not found in the print: nothing to measure by
        return {k: v for k, v in geometry.items() if k != "lines"} | {"spots": []}
    spots = []
    for n, (c, x0, y0, x1, y1) in zip(rows, geometry["spots"]):
        if spots and spots[-1][0] == n and spots[-1][1][0] == c:
            _, (_, a, b, d, _) = spots[-1]
            spots[-1] = (n, [c, a, b, d, y1])
        elif not any(n == m for m, _ in spots):
            spots.append((n, [c, x0, y0, x1, y1]))
    return {**geometry, "spots": [s for _, s in spots]}


def _with_head(geometry, most):
    x0, y0, x1, y1 = (geometry["columns"] or [[0, 0, *geometry["size"]]])[0]
    spots, (first, last) = geometry["spots"], (geometry.get("extents") or [[y0, y1]])[0]
    return {**geometry, "spots": [[0, x0, max(y0, first - 8), x1, spots[0][2] if spots else last + 6], *spots]} if spots or most == 1 else geometry


def _views(geometry):
    """What the model gets to see at once: column by column, or the page as it is."""
    boxes = [tuple(b) for b in geometry["columns"]]
    return boxes if len(boxes) > 1 or boxes and boxes[0][2] - boxes[0][0] < 0.7 * geometry["size"][0] else [None]


def _half(page, geometry):
    """The whole page, or the half of it that prints the questions in this language."""
    return None if ":" not in page.name else (min(b[0] for b in geometry["columns"]), 0, max(b[2] for b in geometry["columns"]), geometry["size"][1])


def _second(page, answers, written=False):
    """The plain reading of the whole page, cut into its questions: {number: question}."""
    texts = [from_layout(a["text"] if ended(a) else unlooped(a["text"])) for a in answers]
    texts = [without_foot(t[after_instructions(t):] if page.first else t, written) for t in texts]
    out, groups = {}, [[]]
    for t in texts:
        heads, here = list(re.finditer(r"(?m)^(\d{1,3})\. ", t)), 0
        for a, b in zip(heads, heads[1:]):
            if a[1] == b[1] and "\n(d) " in t[a.start():b.start()]:          # "16." twice in a row, each with its own options
                groups[-1].append(t[here:b.start()]); groups.append([]); here = b.start()
        groups[-1].append(t[here:])
    for i, q in enumerate([q for g in groups if g for q in split_questions(g, written=written)], 1):
        n = q["n"]
        if n in out and len(out[n]["options"]) > 2:           # one number twice: one of the two was misread, _paired finds out which
            out[-i] = out[n]
        if n is not None or len(q["options"]) > 2 and q["text"].strip():
            out[n if n is not None else -i] = q
        elif i == 1 and written and q["text"].strip():            # parts of a question from the page before
            out[0] = q
    return out


def _end_from_before(page, questions, second):
    """The end of a question that began on the page before: the first reading may take it for no question at all and leave it out."""
    q = questions[0] if questions else None
    top = second[q["n"]]["before"] if q and q["n"] in second and not q["before"].strip() and not page.first else ""
    if len(_SUBPART.findall(top)) < 2 or re.search(r"(?i)\b(?:items?|questions?|q\.?)(?: ?nos?\.?)? ?\d+ ?(?:to|and|-|–)", top):
        return []
    second[q["n"]] = {**second[q["n"]], "before": ""}
    return [{"n": None, "before": "", "text": top, "options": {}, "doubts": [{"part": "text", "why": ALONE}], "witness": [], "gap": False}]


_SUBPART = re.compile(r"(?m)^\W{0,2}(?:[A-E]|[ivx]{1,4}|[a-e]|\d)[.)]\s+\S")


def _paired(questions, second):
    """The two readings may give one question different numbers, where a 13 looks like an 18. Then its words decide which is which."""
    left, out = dict(second), {}
    near = lambda q, s: alike(_all_of(q), _all_of(s))
    for q in questions:
        if q["n"] in left and near(q, left[q["n"]]) >= 0.75:
            out[q["n"]] = left.pop(q["n"])
    for q in questions:
        if q["n"] is not None and q["n"] not in out and left:
            n = max(left, key=lambda k: near(q, left[k]))
            if near(q, left[n]) >= 0.9:
                out[q["n"]] = {**left.pop(n), "seen_as": n}
    return {**{n: s for n, s in left.items() if n > 0}, **out}


def _numbered_by(questions, second, texts):
    """A question whose number was not read here, but in the second reading: [(number, column)]."""
    have, out = {q["n"] for q in questions}, []
    for i, q in enumerate(questions):
        if q["n"] is None and len(q["options"]) > 2 and q["text"].strip():
            free = [n for n in second if n > 0 and n not in have and alike(_all_of(q), _all_of(second[n])) >= 0.9]
            after = next((r["n"] for r in questions[i + 1:] if r["n"] is not None), None)
            if len(free) == 1 and (after is None or free[0] < after):
                q["n"] = free[0]; have.add(q["n"])
                out.append((q["n"], next((c for c, t in enumerate(texts) if q["text"].strip()[:20] in t), 0)))
    return out


def _split(texts, written=False):
    questions = split_questions(texts, written=written)
    empty = [q for q in questions if q["n"] is not None and q["options"] and not q["text"].strip()]
    for q in questions:
        q["doubts"], q["witness"], q["gap"] = [], [], len(empty) > 1 and q in empty        # gaps of a running passage have no text of their own
    return questions


# ------------------------------------------------------------------------------------------------ what looks wrong

def _doubts(q, twin):
    out = [{"part": p, "why": w} for p, w in oddities(q)]
    if q.get("counted") and not twin and "looked again" not in q["witness"]:
        out.append({"part": "text", "why": "its number was not read"})
    if twin:
        out += [{"part": p, "why": "the Hindi page has something else", "read": x, "hindi": y} for p, x, y in against_twin(q, twin)]
    return out


def _once(questions):
    """The same question twice on one page, the second time with a number that nobody read: once is enough."""
    counted = lambda q: any(d["why"] in ("its number was not read", ALONE) for d in q["doubts"])
    return [q for i, q in enumerate(questions) if q["n"] is None or not counted(q) or not any(r is not q and r["n"] is not None and (not counted(r) or j < i) and alike(_all_of(q), _all_of(r)) >= 0.95 for j, r in enumerate(questions))]


_NEEDED = re.compile(r"\b(?:directions?|passage|read the following|given below|information|statements?|(?:items?|questions?|q\.?)(?: ?nos?\.?)? ?\d+ ?(?:to|and|-|–)|(?:following|next) (?:\w+ ){0,3}(?:items?|questions?))\b", re.I)


def _settle(q, name, theirs, fits=None, last=True, near=()):
    r = settle_parts(q["text"], theirs, last, near) if name == "text" and q.get("written") else None
    return r or settle(part(q, name), theirs, name in OPTIONS, fits, last, near)


def _otherwise(q, second, above=""):
    """Where the plain reading of the page has something else. A part that it lacks altogether is no news."""
    out = []
    for name in PARTS if second else ():
        if name == "before" and (not q["before"].strip() and not _NEEDED.search(second["before"]) or above and held(second["before"], above) > 0.85):
            continue                                              # the title that the paper repeats at the top of every page, or the end of the question from the page before
        r = _settle(q, name, [part(second, name)]) if part(second, name).strip() else None
        if r and r.open:
            out.append({"part": name, "why": OTHERWISE, "readings": r.open[0]})
    if second and any(q["options"].values()) and not any(second["options"].values()) and len(second["text"].split()) > 4:
        out.append({"part": "a", "why": NO_OPTIONS})              # asked for options, a model may add some to a question that has none
    return out


def _unread_heads(questions, places, geometry):
    """[(column, box)] where print above the first question of a column has no words."""
    out = []
    for gap in unread(questions, marks_of(places), geometry):
        for s in gap["stretches"]:
            if s["head"] and s["lines"] and s["print"] > 0.3 * full_line(geometry, {s["column"]}) and s["words"] < 1:
                x0, _, x1, _ = geometry["columns"][s["column"]]
                out.append((s["column"], (x0, max(0, s["top"] - 8), x1, s["bottom"] + 6)))
    return out


def _without_crowd(questions, places, geometry):
    """More words than print: such questions are marked, and those of them that have no number on the page are dropped."""
    many = set(crowded(questions, marks_of(places), geometry))
    printed = {n for n, p in places.items() if p.exact}
    out = [q for q in questions if q["n"] not in many or q["n"] in printed]
    for q in out:
        if q["n"] in many:
            q["doubts"].append({"part": "text", "why": CROWDED})
    return out


_IN_NUMBERS = re.compile(r"_{2,}\W*$|\bround(?:ed)?\b|\bcorrect (?:up )?to\b|decimal places?|nearest integer|numerical value|answer in", re.I)


def _mark_unread(questions, places, geometry):
    """A doubt for every question whose place on the page holds clearly more print than words."""
    gaps = {n: g["lines"] for g in unread(questions, marks_of(places), geometry) for n in g["numbers"]}
    for q in questions:
        q["doubts"] = [d for d in q["doubts"] if d["why"] != UNREAD]
        if q["n"] in gaps:
            q["doubts"].append({"part": "text", "why": UNREAD, "lines": gaps[q["n"]]})
    # questions that are answered with a number or in words have no options, and nothing is missing
    without = [q for q in questions if q["n"] is not None and not any(q["options"].values())]
    if without and unit_of(questions, marks_of(places), geometry):
        most = len(without) >= 0.5 * sum(q["n"] is not None for q in questions)
        for q in without:
            if q["n"] not in gaps and (most or _IN_NUMBERS.search(q["text"])):
                q["doubts"] = [d for d in q["doubts"] if d["why"] != "the options are missing"]


def _hesitations(questions, answers):
    """Tokens with a low probability, traced back to the question and the part they stand in."""
    by_n = {q["n"]: q for q in questions if q["n"] is not None}
    for a in answers:
        text = a["text"]
        starts = [(m.start(), m.end(), int(m.group(1))) for m in re.finditer(r"(?m)^\W{0,4}(\d{1,3})\s*[.):]", text) if int(m.group(1)) in by_n]
        for at, token, prob in a.get("low") or []:
            if not _matters(text, at, token, prob):
                continue
            k = max((i for i, s in enumerate(starts) if s[0] <= at), default=-1)
            if k >= 0 and at < starts[k][1]:
                continue                                          # the number itself: the order on the page settles it
            end = starts[k + 1][0] if k + 1 < len(starts) else len(text)
            shared = shared_from(text[starts[k][0]: end]) if k >= 0 else 0
            if shared is not None and (k < 0 or at >= starts[k][0] + shared):
                q, name = by_n.get(starts[k + 1][2]) if k + 1 < len(starts) else None, "before"
                if q is None or not q["before"] or q.get("written") and len(q["before"].split()) < 4:      # nothing, or only SECTION A
                    continue
            else:
                q, labels = by_n[starts[k][2]], re.findall(r"[(\[]\s*([a-e])\s*[)\]]", text[starts[k][0]: at])
                name = labels[-1] if labels and not q.get("written") else "text"
            if not any(d["part"] == name for d in q["doubts"]):
                q["doubts"].append({"part": name, "why": HESITATED, "token": token.strip(), "prob": prob})


def _matters(text, at, token, prob):
    """Digits, signs and letters of formulas count early; ordinary words only when the model was torn."""
    core = token.strip()
    if re.fullmatch(r"[.,:;·-]", core) and text[:at].rstrip()[-1:].isdigit() and text[at + len(token):].lstrip()[:1].isdigit():
        return prob < 0.9                                         # 40-29 for 40.29: a point between digits is worth another look
    if re.fullmatch(r"[$|#*_`\\{}()\[\],;:~&-]*", core) and core not in ("-",):
        return False                                              # how to write it, not what is printed
    line = text[text.rfind("\n", 0, at) + 1: at]
    in_formula = line.count("$") % 2 == 1
    if core[:1] == "\\" or core in ("frac", "dfrac", "text", "mathrm", "left", "right", "quad", "cdot", "times", "begin", "end"):
        return False
    if re.search(r"\d", core) or in_formula:
        return prob < 0.85
    return prob < 0.6


# ------------------------------------------------------------------------------------------------ closer looks

def _close(page, place, side, again=False, written=False):
    ask = (P.PLAIN_ENGLISH if page.both else P.PLAIN) if written and not again else page.ask(P.CLOSE_PART if not place.exact else P.CLOSE_AGAIN if again else P.CLOSE)
    return Look(page.name, ask, place.box, side)


def _alone(page, box, side):
    """A passage read by itself: two looks, and a third one when they differ."""
    a, b = yield [Look(page.name, page.ask(P.ABOVE), box, side), Look(page.name, page.ask(P.ABOVE), box, round(side * 1.3))]
    r = settle(a["text"], [b["text"]])
    if r.open:
        c, = yield [Look(page.name, page.ask(P.ABOVE), box, round(side * 1.6))]
        r = settle(a["text"], [b["text"], c["text"]])
    return r.text


def _look_closer(page, plan, questions, places, geometry, twin, second, led=False):
    """Every doubt gets a closer look and, if that does not settle it, another one. The parts below the number of a question
    are seen in the cut-out question, the text above it in a cut of its own. The plain reading of the page votes, too."""
    unit = unit_of(questions, marks_of(places), geometry)
    todo = []                                                     # (question, parts, how to look at it)
    was = {q["n"]: _all_of(q) for q in questions}
    for q in questions:
        if q["n"] not in places:
            continue
        doubtful = {d["part"] for d in q["doubts"] if d["why"] != COARSE}
        if doubtful & set(OWN) or plan.look_again == "all":
            rest_of_it = runs_on(q["n"], questions, places, geometry)      # it goes on at the top of the next column
            more = lambda side, box=rest_of_it: [Look(page.name, page.ask(P.ABOVE), box, side)] if box else []
            todo.append((q, OWN, lambda side, again, q=q, more=more: [_close(page, places[q["n"]], side, again, q.get("written"))] + more(side)))
        box = above(q["n"], questions, places, geometry, unit) if q["before"] and ("before" in doubtful or plan.look_again == "all") else None
        if box:
            todo.append((q, ("before",), lambda side, again, box=box: [Look(page.name, page.ask(P.ABOVE), box, side)]))
    seen, tails = {}, {}
    for last in (False, True):
        if not todo:
            break
        looks = [look(round(plan.close_side * (1.3 if last else 1)), last) for _, _, look in todo]
        answers = iter((yield [l for pair in looks for l in pair]))
        rest = []
        for (q, names, look), mine in zip(todo, looks):
            a = joined([next(answers) for _ in mine])
            if names == OWN:
                other = _one(a["text"], q, places[q["n"]].exact)
                tails.setdefault(q["n"], []).append(tail(a["text"]))
            else:
                other = {"n": q["n"], "before": a["text"], "text": "", "options": {}}
            others = seen.setdefault((q["n"], names), [second[q["n"]]] if q["n"] in second else [])
            others.append(other and {**other, "close": True})
            if _look_over(q, others, twin.get(q["n"]), names, last):
                rest.append((q, names, look))
        todo = rest
    for q in questions:
        others = [_all_of(o) for o in seen.get((q["n"], OWN), []) if o]
        if plan.twice and others and (all(held(o, was[q["n"]]) < 0.85 and held(was[q["n"]], o) < 0.85 for o in others) if led else _apart(was[q["n"]], others, q["n"] in second)):
            q["doubts"].append({"part": "text", "why": APART})
        near = [o for o in seen.get((q["n"], OWN), []) if o and o.get("close")]
        if near and not any(d["why"] in (COARSE, APART, DIFFER) for d in q["doubts"]) and all(not settle(part(q, x), [part(o, x)], x in OPTIONS).open for o in near for x in OWN if part(q, x).strip()):
            q["doubts"] = [d for d in q["doubts"] if d["why"] != ALONE]      # clear print, and the enlarged picture brings the same words: it was skipped, not made up
        if len(others) > 1 and any(d["why"] == NO_OPTIONS for d in q["doubts"]) and not any(any(o["options"].values()) for o in seen[q["n"], OWN] if o):
            q["options"], q["doubts"] = {}, [d for d in q["doubts"] if d["part"] not in OPTIONS and d["why"] != "the options are missing"]      # made up
    for q, follower in zip(questions, questions[1:]):             # a passage after question q that only the close looks saw
        found = [t for t in tails.get(q["n"], []) if t]
        if len(found) > 1 and not follower["before"] and follower["n"] is not None:
            r = settle(found[0], found[1:])
            follower["before"] = r.text
            follower["doubts"] += [{"part": "before", "why": DIFFER, "readings": o} for o in r.open]


def _all_of(q):
    """A question as one text, without the letters P, Q, R, S that one reading prints before the words and the other after them."""
    t = re.sub(r"[\[(]\s*[P-T]\s*[\])]", " ", " ".join(part(q, p) for p in OWN))
    return re.sub(r"\b([P-T])\s+(?=[P-T]\b)", r"\1", t).replace("[figure]", " ").replace("[unclear]", " ")


def _apart(first, others, plain):
    """Do the readings of a question have nothing in common? A model that sees nothing invents, and with nearly the same words
    in the prompt it invents nearly the same thing. So the plain reading of the page has to agree with one of the others.
    Readings of a printed question shared 0.9 or more on our practice pages, made-up ones 0.6 to 0.85."""
    if plain:                                                     # one may hold more: a drawing in words, or the question beside this one
        return all(alike(others[0], t) < 0.75 and held(t, others[0]) < 0.85 and held(others[0], t) < 0.85 for t in [first, *others[1:]])
    return all(alike(first, t) < 0.9 for t in others)


_AROUND = re.compile(r"\s*\n\W*P\W{0,2}T\W{0,2}O\W*\Z|(?:(?<=\n)|\A)(?:[ \t]*[A-Za-z0-9]{1,2}[ \t]*(?:\n|\Z)){3,}", re.I)      # what an enlarged picture shows beside the text: P.T.O., the letters of a drawing
_MARKS = re.compile(r"(?<=\S)\s*\n?\s*[\[(]?\d{1,2}[\])]?\s*\Z")                                                        # or the marks in the margin, behind a question without options


def _one(text, q, exact=True):
    """The question q in the answer to a close look."""
    n, found = q["n"], split_questions(_AROUND.sub("", text), least=1 if q["options"] else 2, written=q.get("written", False))
    for f in found:
        if not q["options"] and not f["options"] and (m := _MARKS.search(f["text"])) and bare(f["text"][:m.start()]) == bare(q["text"]):
            f["text"] = q["text"]
    for f in found:
        if f["n"] == n:
            return f
    if not exact or any(f["n"] is not None for f in found):       # the picture shows another question: no news about this one
        return None
    found = [f for f in found if f["options"]] or found
    return {**found[0], "n": n} if found else None


def _look_over(q, others, twin, names, last=False):
    """Settle parts of a question among its readings, place by place (see settle.py). True when something is still open."""
    others, still = [o for o in others if o], False
    texts = [q["text"], *(o["text"] for o in others)]
    q["text"], others = one_form(q["text"], texts), [{**o, "text": one_form(o["text"], texts)} for o in others]
    if others:
        q["witness"] = _more(q["witness"], "looked again")
    open_ = {}                                                    # a small sign that is lost from afar is lost in every look from afar, and in the vote:
    for name in {d["part"] for d in q["doubts"] if d["why"] == EQUAL and d["part"] in names}:      # where two options came out alike, only enlarged pictures count
        near = [t for t in (part(o, name) for o in others if o.get("close")) if t.strip()]
        if any(bare_option(t) != bare_option(part(q, name)) for t in near):
            if len(near) > 1 and len({bare_option(t) for t in near}) == 1:
                q.update(with_part(q, name, near[-1]))
            else:
                open_[name] = [part(q, name), *near]
    for name in names:
        theirs, near = [t for t in (part(o, name) for o in others) if t.strip()], [bool(o.get("close")) for o in others if part(o, name).strip()]
        if name in open_:
            if last:
                q["doubts"] = [d for d in q["doubts"] if d["part"] != name] + [{"part": name, "why": DIFFER, "readings": list(dict.fromkeys(open_[name]))}]
            still = still or not last
            continue
        if not theirs:                                            # this part was not in the picture: no news about it
            still = still or any(d["part"] == name for d in q["doubts"])
            continue
        fits = (lambda version, name=name: confirmed_by_twin(with_part(q, name, version), twin, name)) if twin and name in twin else None
        r = _settle(q, name, theirs, fits, last, near if name != "before" else ())      # a cut above a question may catch a line of its neighbour
        if r.changed:
            q.update(with_part(q, name, r.text))
        if name == "text" and "[figure]" not in q["text"] and any(d["why"] == UNREAD for d in q["doubts"]) and any("[figure]" in t for t in theirs):
            q["text"] += "\n[figure]"                             # a drawing that the first look did not mention
        if r.open and not last:
            still = True
            continue
        kept = [d for d in q["doubts"] if d["part"] != name or d["why"] in (UNREAD, ALONE, CROWDED, NO_OPTIONS, COARSE)]
        q["doubts"] = kept + [d for d in _doubts(q, twin) if d["part"] == name and not _settled(d, len(theirs) + 1)] + [{"part": name, "why": DIFFER, "readings": o} for o in r.open]
    now = {(d["part"], d["why"]) for d in _doubts(q, twin)}       # an option that was missing may have come in with another part
    q["doubts"] = [d for d in q["doubts"] if d["why"] in (UNREAD, DIFFER, HESITATED, OTHERWISE, ALONE, CROWDED, NO_OPTIONS, COARSE) or (d["part"], d["why"]) in now]
    return still or not last and any(d["why"] == UNREAD for d in q["doubts"])


def _settled(doubt, looks):
    """Two equal looks settle small oddities (two options that really are printed alike), three that there are no options;
    a clash with the Hindi page stays."""
    return looks > 2 and doubt["why"] == "the options are missing" or doubt["why"] in (EQUAL, "the numbers of the statements have a gap", "a statement named in the options is missing",
                            "a decimal point was perhaps read as a dash")


_ONLY_PRINT = re.compile(r"\W*(?:the|this)?\W*(?:image|picture|photo\w*|scan|page|piece|drawing)\b[^.]{0,120}?\b(?:printed|typed)\s+(?:(?:multiple|exam|test|black|english|hindi)[\w-]*\s+)*(?:question|text|paragraph|passage)s?\b", re.I)


def _description(text):
    """What the model says about a drawing. A sentence that talks about the answer is taken out."""
    text = re.sub(r"\s+", " ", re.sub(r"[*#`]", "", text)).strip()
    keep = [s for s in re.split(r"(?<=[.!?])\s+", text) if not re.search(r"\b(correct|right|answer|option|therefore|hence|solution|so the)\b", s, re.I)]
    return " ".join(keep)


def _more(known, new):
    return known if new in known else known + [new]


_LETTERS = re.compile(r"\W*[P-T](?:\s*[P-T]){2,4}\W*")


def _finish(questions, plan):
    for q in questions:
        q["n"] = q["n"] or None                                   # 0 stood for the question from the page before
        if sum(bool(_LETTERS.fullmatch(t)) for t in q["options"].values()) > 2:      # an order of sentences: SQR P is SQRP
            q["options"] = {o: re.sub(r"\s+", "", t) if _LETTERS.fullmatch(t) else t for o, t in q["options"].items()}
        q["sure"] = not (plan.warn and q["doubts"])
        nothing = [d for d in q["doubts"] if d["why"] in (APART, CROWDED)]
        if nothing and plan.warn:
            q.update(text="[unclear]", options={o: "[unclear]" for o in q["options"]}, doubts=nothing[:1], unreadable=True)
    return {"questions": questions}


def convert(pages: list[Page], readings: Readings, plan: Plan = Plan()) -> dict[str, dict]:
    done = drive((read_page(p, plan, readings) for p in pages), readings)
    return {p.name: r for p, r in zip(pages, done)}
