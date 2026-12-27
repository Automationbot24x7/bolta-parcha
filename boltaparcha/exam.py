"""From checked pages to one exam: questions that run over a page break are joined, shared passages are
handed to every question they belong to, and options printed once in the directions are given to each question."""
from __future__ import annotations

import re
from collections import Counter

from .check import oddities
from .split import _FOR_BLIND, _SECTION, say_marks, split_options, worth

_NUMBER_WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}


_GOES_ON = re.compile(r"\W*(?:[a-z]|OR\b|Reason\b|[(\[]?[B-D][)\].]|[(\[](?:ii|iii|iv|v|vi|[b-e])[)\]])")     # how the rest of a question begins


_LATER_PART = re.compile(r"\W*[(\[]\s*[b-h]\s*[)\]]")                                                                      # 1.(d), when 1.(a) stood on the page before


def goes_on(q: dict) -> bool:
    """Further parts of a question that is answered in writing: 1.(d) and 1.(e) at the top of the next page."""
    return not any(q["options"].values()) and bool(_LATER_PART.match(q["text"]))


def without_running_heads(pages: list[dict]) -> list[dict]:
    """The title that a paper repeats at the top of its pages is not part of the first question there."""
    top = lambda q: "before" if q["before"].strip() or q["n"] is not None else "text"
    heads = [[l.strip() for l in p["questions"][0][top(p["questions"][0])].strip().split("\n")[:2]] if p["questions"] else [] for p in pages]
    often = {l for h in heads for l in h if l and sum(l in other for other in heads) >= 3}
    out = []
    for p, h in zip(pages, heads):
        n = next((i for i, l in enumerate(h) if l not in often), len(h))
        if n:
            q, name = p["questions"][0], top(p["questions"][0])
            p = {**p, "questions": [{**q, name: "\n".join(q[name].strip().split("\n")[n:]).strip()}] + p["questions"][1:]}
        out.append(p)
    return out


def count_on(pages: list[dict]) -> list[dict]:
    """Question numbers go on from page to page. Where 18, 19, 20 were read and 13, 14, 15 are due, the other readings (in "also"),
    the next page and the size of the jump decide. "follows" says that no page is missing between this one and the one before."""
    last, out = None, []
    for i, p in enumerate(pages):
        asked = [dict(q) for q in p["questions"]]
        nameless = asked[0] if asked and asked[0]["n"] is None and len(asked[0]["options"]) > 2 and asked[0]["text"].strip() else None
        if nameless and last and p.get("follows") and out and all(out[-1]["questions"][-1]["options"].get(o) for o in "abcd") and any(q["n"] == last + 2 for q in asked[1:2]):
            nameless["n"] = last + 1
        qs = [q for q in asked if q["n"] is not None]
        if last and qs and p.get("follows"):
            due, first = last + 1, qs[0]["n"]
            if first != due and not (first <= 2 and last >= 5):
                votes = Counter(n - j for j, q in enumerate(qs) for n in q.get("also", []) + ([] if q.get("counted") else [q["n"]]))
                after = next((q["n"] for q in pages[i + 1]["questions"] if q["n"] is not None), None) if i + 1 < len(pages) and pages[i + 1].get("follows") else None
                if votes[due] > votes[first] or after == due + len(qs) or abs(first - due) > 3 and votes[first] < 1.5 * len(qs):
                    for j, q in enumerate(qs):
                        q["n"] = due + j
                        q["doubts"] = [d for d in q.get("doubts", []) if d["why"] != "its number was not read"]
                        q["sure"] = q.get("sure", True) or not q["doubts"]
        last = qs[-1]["n"] if qs else last
        out.append({**p, "questions": asked})
    return out


def join_pages(pages: list[dict]) -> list[dict]:
    """pages: [{"page": 12, "questions": [...]}] in reading order. Returns the questions of the whole paper."""
    out, pages = [], count_on(without_running_heads(pages))
    for p in pages:
        for k, q in enumerate(p["questions"]):
            q = {**q, "page": p["page"]}
            prev = out[-1] if out else None
            if q["n"] is None and k == 0 and prev and len(prev["options"]) < 4:
                _append(prev, q)                          # the end of a question from the page before
            elif q["n"] is None and not q["text"].strip() and not q["options"]:
                out.append(q)                             # directions at the foot of a page: they go to the next question
            elif prev and q["n"] is not None and q["n"] == prev["n"] and q["page"] != prev["page"] and goes_on(q) and not any(prev["options"].values()):
                _append(prev, {**q, "text": "\n".join(x for x in (q["before"], q["text"]) if x.strip())})
            elif q["n"] is not None:
                if k == 0 and prev and prev["n"] is not None and not any(prev["options"].values()) and _GOES_ON.match(q["before"]):
                    lines = q["before"].split("\n")               # a question to be answered in words, and its end on the next page
                    at = next((i for i, l in enumerate(lines) if _SECTION.match(l)), len(lines))
                    q["before"] = "\n".join(lines[at:])
                    _append(prev, {"text": "\n".join(lines[:at]), "options": {}, "doubts": []})
                if prev and prev["n"] is None:
                    q["before"] = "\n".join(x for x in (prev["before"], q["before"]) if x.strip())
                    out.pop()
                out.append(q)
    out = [{k: v for k, v in q.items() if k != "also"} for q in out if q["n"] is not None]
    parts = [[]]                                              # physics, chemistry: some papers count from 1 again in every part
    for q in out:
        if q["n"] <= 2 and len(parts[-1]) >= 5 and parts[-1][-1]["n"] >= 5 and q["page"] != parts[-1][0]["page"] and any(r["n"] == q["n"] + 1 and r["page"] >= q["page"] for r in out[out.index(q) + 1:]):
            parts.append([])
        parts[-1].append(q)
    if len(out) > 1 and not any(any(q["options"].values()) for q in out):      # a paper that is answered in writing: no options are missing
        for q in out:
            q["doubts"] = [d for d in q.get("doubts", []) if d["why"] != "the options are missing"]
            q["sure"] = not q["doubts"]
    _as_announced(out)
    _say_marks(out)
    _marks_add_up(out)
    done, off = [], 0
    parts = [_with_gaps(part_) for part_ in parts]
    for k, part_ in enumerate(parts):
        unique = {}
        for q in part_:                                       # the same number twice: the one that could be read
            if q["n"] not in unique or unique[q["n"]].get("unreadable") and not q.get("unreadable"):
                unique[q["n"]] = q
        shared = share(list(unique.values()))
        for q in shared:
            if k:                                             # they count on here, and say which number they have on paper
                q["printed"] = q["n"]; q["n"] += off
                if q.get("shared"):
                    q["shared"] = {**q["shared"], "first": q["shared"]["first"] + off, "last": q["shared"]["last"] + off}
        done += shared
        off = max(q["n"] for q in done) if done else 0
    return done


_IN_ALL = re.compile(r"(\d{1,2})\s*(?:[×x]|\\times)\s*(\d{1,2})\s*=\s*(\d{2,3})")


def _as_announced(questions):
    """"Answer the following : 10×5=50" stands for five parts with ten marks each. Fewer were read? Then one is missing, and the student hears it."""
    for q in questions:
        at = [m.start() for m in re.finditer(r"(?m)^[ \t]*[(\[]\s*[a-z]\s*[)\]]", q["text"])] if not any(q["options"].values()) else []
        m = _IN_ALL.search(q["text"][:at[0]]) if at else None
        if m and int(m[1]) * int(m[2]) == int(m[3]):
            marks = [int(w) for w in (worth(q["text"][a:b].strip()) or "" for a, b in zip(at, at[1:] + [len(q["text"])])) if w.isdigit()]
            usual = max(set(marks), key=marks.count) if marks else None
            parts = int(m[2]) if usual == int(m[1]) else int(m[1]) if usual == int(m[2]) else min(int(m[1]), int(m[2]))
            if len(at) < parts:
                q["doubts"] = q.get("doubts", []) + [{"part": "text", "why": f"the paper announces {parts} parts, and only {len(at)} were read"}]
                q["sure"] = False


def _marks_add_up(questions):
    """Most papers in writing give every question the same marks. Where the parts of one add up to something else, a part or its marks were lost."""
    sums = {}
    for q in questions:
        at = re.search(r"(?m)^[ \t]*\([a-j]\)", q["text"])
        parts = [sum(map(int, re.findall(r"\d+", m))) for m in re.findall(r"\((\d+(?:\s*\+\s*\d+)*) marks\)", q["text"][at.start():])] if at and not any(q["options"].values()) else []
        if parts:
            sums[id(q)] = sum(parts)
    usual = max(set(sums.values()), key=list(sums.values()).count) if sums else 0
    same = sum(v == usual for v in sums.values())
    for q in questions:
        if same > 3 and same >= 0.6 * len(sums) and sums.get(id(q), usual) != usual:
            q["doubts"] = q.get("doubts", []) + [{"part": "text", "why": f"the marks of its parts add up to {sums[id(q)]}, and in the other questions to {usual}"}]
            q["sure"] = False


def _separate_footer(q):
    """One look may put a sheet label between two copies of the final mark."""
    match = re.search(r"(?<=[.?!])\s+([1-9]\d?)\s*\n\s*([^\n]{1,60}\s*/\s*(?:model|sample|practice|mock|question) paper)\s*\n\s*\1\s*\Z", q["text"],re.I)
    if not match:
        return
    label = match[2].strip()
    q["text"] = q["text"][:match.start()] + "\n" + match[1]
    for d in q.get("doubts",[]):
        if any(label in r for r in d.get("readings",[])):
            d.update(why="a possible page footer was separated from the final mark. Please check the last line")
            d.pop("readings",None)


def _say_marks(questions):
    """'... control of soil erosion. 8' becomes '... (8 marks)' where a paper prints the marks behind its questions and their parts."""
    cut = {}
    for q in questions:
        if not any(q["options"].values()):
            _separate_footer(q)
            at = [0] + [m.start() for m in re.finditer(r"(?m)^[ \t]*[(\[]\s*[a-h]\s*[)\]]", q["text"]) if m.start()] + [len(q["text"])]
            cut[id(q)] = [q["text"][a:b].strip() for a, b in zip(at, at[1:])]
    pieces = [p for ps in cut.values() for p in ps]
    if sum(worth(p) is not None for p in pieces) < max(2, 0.3 * len(pieces)):
        return
    for q in questions:
        if id(q) in cut:
            q["text"] = "\n".join(map(say_marks, cut[id(q)]))


def _with_gaps(questions, most=10):
    """A number that is missing between two others must not go unnoticed: it gets a place that says so."""
    out = []
    for q in questions:
        if out and 1 < q["n"] - out[-1]["n"] <= most + 1:
            a, letters = out[-1], [o for o in "abcde" if out[-1]["options"].get(o) or q["options"].get(o)]
            out += [{"n": n, "page": a["page"], "before": "", "text": "[unclear]", "options": {o: "[unclear]" for o in letters}, "witness": [], "sure": False,
                     "unreadable": True, "doubts": [{"part": "text", "why": "was not found", "between": [a["n"], q["n"]]}]} for n in range(a["n"] + 1, q["n"])]
        out.append(q)
    return out


def _append(q, rest):
    was = any(q["options"].values()) or any("options are missing" in d["why"] for d in q.get("doubts", []))
    if rest["text"].strip():
        last = [o for o in "abcde" if q["options"].get(o)]
        if last:
            q["options"][last[-1]] = (q["options"][last[-1]] + " " + rest["text"]).strip()
        else:
            q["text"] = (q["text"] + (" " if re.search(r"(?:^|\n)\([a-h]\)\Z", q["text"].rstrip()) else "\n") + rest["text"]).strip()      # the letter of a part at the foot of a page, its words overleaf
            own = _FOR_BLIND.search(q["text"])                    # their own version of this question stands on the next page
            if own and len(q["text"]) - own.end() > 20:
                q["text"], q["version"] = q["text"][own.end():].strip(), "for visually impaired candidates"
    q["options"] = {**rest["options"], **q["options"]}
    if rest.get("figure"):
        q["figure"] = " ".join(x for x in (q.get("figure"), rest["figure"]) if x)
    q["doubts"] = [d for d in q.get("doubts", []) if "options are missing" not in d["why"] and "an option is missing" not in d["why"]] + [{**d, "part": "text"} if d["part"] == "before" else d for d in rest.get("doubts", [])]
    q["doubts"] += [{"part": p, "why": w} for p, w in oddities(q) if w != "the options are missing" or was]
    q["sure"] = not q["doubts"]


_MANY = re.compile(r"\bone or more\b[^.\n]{0,60}\b(?:options?|choices?|alternatives?|answers?)\b|\bmore than one (?:correct )?(?:option|answer|choice|alternative)s?\b[^.\n]{0,30}\b(?:correct|right|true)\b|\bmultiple correct\b", re.I)


def reach(before: str, n: int) -> int | None:
    """Last question number a shared text is meant for, when it says so."""
    before = re.sub(r"</?[a-z]+>|\*\*", "", before)
    m = re.search(r"(?:items?|questions?|Q\.?)\s*(?:nos?\.?\s*)?(\d{1,3})\s*(?:to|and|-|–|&)\s*(\d{1,3})", before, re.I)
    if m and int(m.group(1)) <= n <= int(m.group(2)):
        return int(m.group(2))
    m = re.search(r"next\s+(?:(\d{1,2})|([a-z]+))\s*(?:\(\s*\w+\s*\)\s*)?(?:items?|questions?)", before, re.I)
    if m:
        k = int(m.group(1)) if m.group(1) else _NUMBER_WORDS.get(m.group(2).lower())
        if k:
            return n + k - 1
    m = re.search(r"(?:following|next)\s+(?:(\d{1,2})|(" + "|".join(list(_NUMBER_WORDS)[1:]) + r"))\s*(?:\(\s*\w+\s*\)\s*)?(?:items?|questions?)", before, re.I)
    if m:
        k = int(m.group(1)) if m.group(1) else _NUMBER_WORDS[m.group(2).lower()]
        return n + k - 1
    m = re.search(r"\bthe\s+(?:(\d{1,2})|(" + "|".join(list(_NUMBER_WORDS)[1:]) + r"))\s*(?:\(\s*\w+\s*\)\s*)?(?:items?|questions?)\s*(?:\(\s*\w+\s*\)\s*)?(?:that|which)\s+follow", before, re.I)
    if m:                                                     # "the two items (02) that follow"
        return n + (int(m.group(1)) if m.group(1) else _NUMBER_WORDS[m.group(2).lower()]) - 1
    m = re.search(r"section\s+(?:contains|has|consists of)\s+(?:(\d{1,2})|(" + "|".join(list(_NUMBER_WORDS)[1:]) + r"))\s*(?:\(\s*\w+\s*\)\s*)?(?:multiple choice |matching )?(?:list sets|items?|questions?)", before, re.I)
    if m:                                                     # "This section contains THREE (03) questions."
        return n + (int(m.group(1)) if m.group(1) else _NUMBER_WORDS[m.group(2).lower()]) - 1
    if re.search(r"\bnext\s+(?:item|question)\b", before, re.I):      # "In the next item some parts of a sentence have been jumbled up."
        return n
    return None


def share(questions: list[dict]) -> list[dict]:
    """Give every question the shared text that belongs to it: {"text", "first", "last"}."""
    now = None
    for i, q in enumerate(questions):
        if q.get("before", "").strip():
            last = reach(q["before"], q["n"])
            if last is None:                              # until the next directions, passage or odd one out
                last = q["n"]
                for r in questions[i + 1:]:
                    if r.get("before", "").strip():
                        break
                    last = r["n"]
                if not re.search(r"direction|passage|statement|each of|in this section|items", q["before"], re.I):
                    last = q["n"]
            stem, opts = split_options(q["before"])
            now = {"text": q["before"], "first": q["n"], "last": last, "options": opts if len(opts) == 4 else {}}
        q["shared"] = now if now and now["first"] <= q["n"] <= now["last"] else None
        if q["options"] and _MANY.search((q["shared"] or {}).get("text", "") + "\n" + q["text"]):
            q["many"] = True                              # "ONE OR MORE THAN ONE of these four options is correct"
        if q["shared"] and now["options"] and not any(v.strip() for v in q["options"].values()):
            q["options"] = dict(now["options"])           # 'Statement (I) ... Statement (II) ...': the options stand in the directions
            q["options_from_directions"] = True
            q["doubts"] = [d for d in q.get("doubts", []) if "options are missing" not in d["why"]]
            q["sure"] = not q["doubts"]
    return questions
