"""Check the form of the answer key files: complete, numbered in order, four options, balanced maths.

  python eval/check_key.py            every page of the key
  python eval/check_key.py 09-p004    only the pages named
  python eval/check_key.py --second   the pages that were typed a second time, blind
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, "key")
FIELDS = {"n", "before", "text", "options", "figure", "part", "unsure"}      # "after" is optional: text printed below the options


def problems(page):
    path = os.path.join(KEY, page + ".json")
    if not os.path.exists(path):
        return ["file is missing"], 0
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        return [f"not valid JSON: {e}"], 0
    out, last = [], None
    if d.get("page") != page:
        out.append(f"page field says {d.get('page')}")
    qs = d.get("questions", [])
    if not qs:
        out.append("no questions")
    for k, q in enumerate(qs):
        tag = f"Q{q.get('n')}"
        written = page.startswith("X")                      # the second set: parts with letters and marks, options only where they are printed
        if set(q) - {"after"} != FIELDS | ({"letter", "marks"} if written else set()):
            out.append(f"{tag}: fields differ: {sorted(set(q) ^ FIELDS)}")
            continue
        if q["n"] is not None:
            if last is not None and q["n"] != last + 1 and not (written and (q["n"] == last and q["letter"] or last == 0)):
                out.append(f"{tag}: comes after Q{last}")
            last = q["n"]
        elif q["part"] == "whole":
            out.append(f"{tag}: no number but marked whole")
        if q["part"] not in ("whole", "starts earlier", "goes on"):
            out.append(f"{tag}: part is {q['part']!r}")
        if q["part"] == "whole" and sorted(q["options"]) != ["a", "b", "c", "d"] and not (written and not q["options"]):
            out.append(f"{tag}: options are {sorted(q['options'])}")
        for name, t in [("before", q["before"]), ("text", q["text"]), ("figure", q["figure"])] + sorted(q["options"].items()):
            if not isinstance(t, str):
                out.append(f"{tag} {name}: not text"); continue
            if t.count("$") % 2:
                out.append(f"{tag} {name}: odd number of dollar signs")
            maths = "".join(re.findall(r"\$([^$]*)\$", t))
            if maths.count("{") != maths.count("}"):
                out.append(f"{tag} {name}: braces do not balance")
            if re.search(r"[\t\f\b\r]", t):
                out.append(f"{tag} {name}: a lost backslash (tab, form feed or carriage return in the text)")
            plain = re.sub(r"\$[^$]*\$", " ", t)
            if re.search(r"[²³⁰¹⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉√∫∑]|\\[a-z]+", plain):
                out.append(f"{tag} {name}: maths outside dollar signs: {plain.strip()[:60]!r}")
            if "·" in t:
                out.append(f"{tag} {name}: raised dot, type a full stop for a decimal point or \\cdot for a product")
        if q["part"] == "whole" and not q["text"].strip() and not all(o.strip() for o in q["options"].values()) and "___" not in json.dumps(qs):
            out.append(f"{tag}: empty text")
        if ("[figure]" in q["text"]) != bool(q["figure"].strip()):
            out.append(f"{tag}: figure note and [figure] mark do not go together")
    return out, sum(q.get("n") is not None for q in qs)


def main():
    global KEY
    if "--second" in sys.argv:
        sys.argv.remove("--second")
        KEY = os.path.join(HERE, "key_second")
    pages = sys.argv[1:] or sorted(f[:-5] for f in os.listdir(KEY) if f.endswith(".json"))
    bad = total = 0
    for p in pages:
        out, n = problems(p)
        total += n
        if out:
            bad += 1
            print(p); [print("   ", o) for o in out]
    print(f"{len(pages)} pages, {total} questions, {bad} pages with something to fix")


if __name__ == "__main__":
    main()
