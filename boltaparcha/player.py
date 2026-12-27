"""Write the practice exam as one HTML file that works without a network, with a screen reader or with its own voice."""
from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import re

from .speak import Page, question_letters

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "player")
NAMES = {"before": "the shared text", "text": "the text of the question", "after": "the note under the options"}


def printed(o: str, labels: str) -> str:
    """The label of an option as the paper prints it: A to E, or 1 to 5."""
    return labels["abcde".index(o)]


def duration(minutes: int) -> str:
    h, m = divmod(int(minutes), 60)
    return " ".join(x for x in (f"{h} hour{'s' if h != 1 else ''}" if h else "", f"{m} minutes" if m else "") if x)


def listing(numbers) -> str:
    s = [str(n) for n in numbers]
    return s[0] if len(s) == 1 else ", ".join(s[:-1]) + " and " + s[-1]


def warning(q: dict, pages: Page, both, labels="ABCDE") -> str:
    """What the student hears before a question that did not pass all checks: part by part, each thing once. Plain text with $formulas$."""
    by, lines = {}, []
    at = f" Ask someone to look at page {q['page']} of the printed paper" + (f", {q['place']}" if q.get("place") else "") + "." if q.get("page") else ""
    if q.get("unreadable") and "between" in q["doubts"][0]:
        a, b = q["doubts"][0]["between"]
        return f"This question was not found. The numbers that were read jump from {a} to {b}. Ask someone to look for it in the printed paper, after question {a}" + (f" on page {q['page']}." if q.get("page") else ".")
    if q.get("unreadable"):
        return "This question could not be read. The machine read it in several ways, and they have nothing in common. They are not shown, because they may be made up." + at
    for d in q.get("doubts", []):
        by.setdefault(d["part"], []).append(d)
    for name, doubts in by.items():
        where = NAMES.get(name) or f"option {printed(name, labels)}"
        start, again = where[0].upper() + where[1:], ""
        for reads in [list(dict.fromkeys(r.strip() for r in d["readings"] if r.strip())) for d in doubts if d.get("readings")]:
            if len(reads) > 1 and max(map(len, reads)) <= 60:
                lines.append(f"{'Another place in it' if again else start} was read as " + ", or ".join(f"“{r}”" for r in reads) + ".")
            elif not again:
                lines.append(f"{start} was read in different ways.")
            again = "yes"
        disagreements = [d for d in doubts if "hindi" in d]
        # Say both values. A number replacing an unknown can disclose the answer.
        disagreements.sort(key=lambda d:str(d["hindi"]).isalpha()==str(d["read"]).isalpha())
        hindi = bool(disagreements)
        for clash in disagreements[:3]:
            lines.append(f"In {where} the English page has “{clash['read']}”, and the Hindi page has “{clash['hindi']}”.")
        for d in doubts:
            why, n = d["why"], round(d.get("lines", 0))
            if d.get("readings") or "hindi" in d or "hesitated" in why and (again or hindi):
                continue                                          # said already, and more exactly
            lines.append("The print of this page is very coarse. Letters and digits may be wrong." if "very coarse" in why else
                         "Only one of the two readings of this page has this question." if "does not have" in why else
                         "Only one of the two readings of this page has options here. They may be made up." if "no options here" in why else
                         f"Near this question the paper holds more print than was read{f', about {n} lines' if n > 1 else ', about one line' if n else ''}. It may be a drawing or a missing part." if "printed here" in why
                         else f"{start}. {why.capitalize()}." if "after a table" in why
                         else f"In {where} something is missing: {why}." if "missing" in why
                         else "The number of this question could not be read. It is counted from the question before." if "number was not read" in why
                         else f"The machine was not certain of {where}." if "hesitated" in why
                         else f"A place in {where} could not be read." if "could not read" in why
                         else f"A formula in {where} may be wrong." if "formula" in why
                         else f"{start}: {why}.")
    if not lines:
        return ""
    return "Not sure. " + " ".join(list(dict.fromkeys(lines))[:4]) + at


def question_html(q: dict, p: Page, total: int, labels="ABCDE") -> tuple[str, dict]:
    n, shared = q["n"], q.get("shared")
    both = question_letters(q, shared["text"] if shared else "")
    used: list[str] = []
    voice = {"shared": [], "text": [], "after": [], "options": {}, "doubt": "", "again": ""}
    parts = [f'<h2 id="h{n}" tabindex="-1">Question {n}</h2><span class="no" aria-hidden="true">{n}</span>', '<p class="state">Not answered</p>']
    note = warning(q, p, both, labels)
    if note:
        voice["doubt"] = p.voice(note, both)
        parts.append(f'<p class="warned" role="note">{p.inline(note, both)}</p>')
    if q.get("version"):
        parts.append('<p class="place">The paper prints this question twice. This is the version for visually impaired candidates.</p>')
    if shared:
        span = f"question {shared['first']}" if shared["first"] == shared["last"] else f"questions {shared['first']} to {shared['last']}"
        body = p.to_html(shared["text"], both, used)
        if n == shared["first"]:
            voice["shared"] = p.to_voice(shared["text"], both)
            parts.append(f'<div class="shared" role="group" aria-label="For {span}"><h3>For {span}</h3>{body}</div>')
        else:
            voice["again"] = f"This question belongs to the shared text of {span}. Press S to hear it."
            voice["passage"] = p.to_voice(shared["text"], both)
            parts.append(f'<details class="shared"><summary>Shared text for {span}</summary>{body.replace(" data-s", "")}</details>')
    text = q["text"] if q["text"].strip() else (f"Gap {n} in the text." if shared and re.search(rf"\(\s*{n}\s*\)", shared["text"]) else "")
    in_words = not any(q["options"].values())                     # (a), (b), (c) are then parts of the question, each on a line of its own
    voice["text"] = p.to_voice(text, both, q.get("figure", ""), in_words)
    parts.append(f'<div class="stem">{p.to_html(text, both, used, q.get("figure", ""), in_words)}</div>')
    options = p.options(q, both, used)
    rows = []
    unsure = {d["part"] for d in q.get("doubts", [])}
    for o, (h, v) in options.items():
        voice["options"][o] = v
        flag = '<span class="unsure">not sure:</span> ' if o in unsure else ""
        if flag:
            voice["options"][o] = "not sure: " + v
        rows.append(f'<label class="opt" data-o="{o}"><input type="{'checkbox' if q.get('many') else 'radio'}" name="q{n}" value="{o}"><span class="key">{printed(o, labels)}</span><span class="say">,&nbsp;</span><span class="txt">{flag}{h}</span><span class="tick" aria-hidden="true">✓</span></label>')
    if rows:
        parts.append(f'<fieldset><legend>Options for question {n}{'. More than one can be right.' if q.get('many') else ''}</legend>{"".join(rows)}</fieldset>')
    else:                                                         # to be answered in words or with a number
        parts.append(f'<div class="write"><label for="w{n}">Your answer to question {n}</label><textarea id="w{n}" rows="4" autocomplete="off"></textarea></div>')
    if q.get("after", "").strip():
        voice["after"] = p.to_voice(q["after"], both)
        parts.append(f'<div class="stem">{p.to_html(q["after"], both, used)}</div>')
    walk = [f for f in dict.fromkeys(used) if any(x["id"] == f and x["steps"] for x in p.formulas.values())]
    parts.append('<div class="tools"><button data-do="mark" aria-pressed="false">Mark for later</button><button data-do="clear">Take the answer back</button>'
                 + (f'<button data-do="walk">Walk through the formula{"s" if len(walk) > 1 else ""}</button>' if walk else "") + "</div>")
    if q.get("page"):
        parts.append(f'<p class="place">Printed paper: page {q["page"]}{", " + q["place"] if q.get("place") else ""}{", question " + str(q["printed"]) + " there" if q.get("printed") else ""}</p>')
    return f'<section class="q{" doubt" if note else ""}" id="q{n}" data-n="{n}">{"".join(parts)}</section>', {"n": n, "v": voice, "f": walk, **({} if rows else {"w": 1}), **({"m": 1} if rows and q.get("many") else {})}


def count(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def build(exam: dict) -> str:
    """exam: {"title", "kicker", "minutes", "minus", "footer", "questions": [...]} (see exam.join_pages)."""
    p = Page()
    sections, data = [], []
    digits = sum(q.get("labels") == "12345" for q in exam["questions"])
    labels = "12345" if digits > len(exam["questions"]) / 2 else "ABCDE"
    for q in exam["questions"]:
        h, d = question_html(q, p, len(exam["questions"]), labels)
        sections.append(h); data.append(d)
    minutes = int(exam.get("minutes") or 120)
    extra = round(minutes / 60 * 20)
    doubtful = [d["n"] for d in data if d["v"]["doubt"]]
    few = len(doubtful)
    sure = (f'<div class="warned"><p><b>{"One question has" if few == 1 else f"{few} questions have"} a part that is not sure: {listing(doubtful)}.</b> You will hear a warning before '
            f'{"it" if few == 1 else "each of them"}.</p></div>' if few else "<p>No conflicts flagged. The scan may still contain reading errors.</p>")
    sure += "".join(f'<div class="warned"><p>{html.escape(note)}</p></div>' for note in exam.get("notes", []))
    formulas = {x["id"]: {"say": x["say"], "mathml": x["mathml"], "steps": x["steps"]} for x in p.formulas.values() if x["steps"]}
    ident = hashlib.sha256(json.dumps([exam["title"], minutes, labels, [
        [q["n"],q["text"],q["options"],q.get("shared"),q.get("many")] for q in exam["questions"]
    ]],sort_keys=True).encode()).hexdigest()[:20]
    blob = {"id": ident, "title": exam["title"], "minutes": minutes, "extra": extra, "labels": labels, "questions": data, "formulas": formulas}
    if exam.get("sample_key"):
        blob["sampleKey"] = exam["sample_key"]
    written = not any(any(q["options"].values()) for q in exam["questions"])
    most = max([4] + [len(q["options"]) for q in exam["questions"]])
    return fill_page("page.html", title=html.escape(exam["title"]), kicker=html.escape(exam.get("kicker", "Practice exam")), keys=f"{labels[0]} to {labels[most - 1]}",
                     do="Enter to write" if written else f"{labels[0]} to {labels[most - 1]} to answer", form="with a field for your answer" if written else "the options are radio buttons", check=" hidden" if written else "",
                     facts=f"{count(len(data), 'question')}. Practice time {duration(minutes)}.", sure=sure, clock=duration(minutes), extra=duration(extra) or "0 minutes",
                     minus=html.escape(str(exam.get("minus", "1/3"))), footer=html.escape(exam.get("footer", FOOTER)), questions="\n".join(sections),
                     script=_read("app.js"), data=json.dumps(blob, ensure_ascii=False).replace("</", "<\\/"))


def _read(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return f.read()


def fill_page(name, **fill):
    """A page template with its style, its font and its texts, in one file."""
    with open(os.path.join(HERE, "fonts", "atkinson-next.woff2"), "rb") as f:
        font = base64.b64encode(f.read()).decode()
    fill["style"] = _read("style.css").replace("{{font}}", font)
    return re.sub(r"\{\{(\w+)\}\}", lambda m: fill[m.group(1)], _read(name))


FOOTER = ("Bolta Parcha is built on BharatGen Patram 1.5 7B. Practice only. "
          "Independent of all examination bodies. Check disputed readings against the original.")
