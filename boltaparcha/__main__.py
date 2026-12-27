"""A scanned question paper in, a talking practice exam out.

  python -m boltaparcha paper.pdf --server http://localhost:8000/v1 --title "Model paper" --minutes 30 -o exam.html

The model runs behind any server with the usual chat interface (see README for the one command that starts it).
Everything it answers is kept in <output>.readings.jsonl, so a second run without --server gives the same exam again.
"""
import argparse, hashlib, json, os, re, sys, time
from dataclasses import replace

from PIL import Image, ImageOps

from . import prompts
from .convert import COARSE, Page, Plan, convert
from .exam import goes_on, join_pages
from .locate import find_questions
from .pages import booklet, column_boxes, cut_out, forget, in_two_languages, look_at_page, prepare, ragged_left, sideways, sort_pages, twin_of
from .player import FOOTER, build, listing
from .readings import Look, Readings, Server
from .split import two_languages


PICTURES = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp")


def pictures(path):
    """The pages of a PDF, or of a folder with pictures, as grey pictures."""
    if os.path.isdir(path):
        path = [os.path.join(path, f) for f in sorted(os.listdir(path)) if f.lower().endswith(PICTURES)]
    elif path.lower().endswith(PICTURES):
        path = [path]
    if isinstance(path, list):
        found = (ImageOps.exif_transpose(Image.open(f)).convert("L") for f in path)
    else:
        from .pdf import pages, picture
        found = (picture(p) for p in pages(path))
    return [half for img in found for half in booklet(img)]


def fingerprint(path):
    """Bind a CLI replay to the bytes of this paper, including the order of a photo folder."""
    files = ([os.path.join(path, name) for name in sorted(os.listdir(path)) if name.lower().endswith(PICTURES)]
             if os.path.isdir(path) else [path])
    if not files:
        raise ValueError("No pictures found. Choose a PDF or a folder of numbered page images.")
    digest = hashlib.sha256()
    for file in files:
        with open(file, "rb") as f:
            digest.update(hashlib.file_digest(f, "sha256").digest())
    return digest.hexdigest()


def checked_book(paper, base, server, model):
    path = base + ".readings.jsonl"
    stamp = base + ".source.json"
    identity = {"sha256": fingerprint(paper), "model": model}
    if os.path.isfile(path):
        if not os.path.isfile(stamp):
            raise ValueError("This output has readings without a source fingerprint. Choose a new -o file and use --server.")
        with open(stamp, encoding="utf8") as f:
            if json.load(f) != identity:
                raise ValueError("This output belongs to a different paper or model. Choose a new -o file so the readings stay separate.")
    elif server is None:
        raise ValueError("No saved readings for this output. Start Patram and pass --server, or use the sample command in README.md.")
    else:
        os.makedirs(os.path.dirname(os.path.abspath(path)),exist_ok=True)
        with open(stamp, "w", encoding="utf8") as f:
            json.dump(identity, f)
    return Readings(path, server)


def page_numbers(text, last):
    out = set()
    for part in (text or f"1-{last}").split(","):
        a, _, b = part.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


class Layout:
    """Which pages to read, how they were turned, and where the same questions stand in Hindi."""

    def __init__(self, images, only=None, both=False):
        """both: it is known that every page prints its questions in Hindi and in English."""
        self.images, self.straight = [cut_out(i) for i in images], {}
        info = sort_pages(self.images)
        for p in info:
            if (p.kind == "text" or p.ink > 0.01) and sideways(self.images[p.index]):
                self.images[p.index] = self._turned(self.images[p.index], (90, 270))
        self.info = info = sort_pages(self.images)
        text = [p for p in info if p.kind == "text" and (p.index or len(info) == 1)]
        both = both or in_two_languages(info)
        alone = both or sum(p.hindi_share < 0.25 for p in text) < 0.2 * len(text)      # no page is English only: both languages on every page
        self.pages, self.twins, self.only_hindi = [], {}, []
        if len(info) > 1 and info[0].kind == "text" and (info[0].script != "hindi" or alone) and not (only and 1 not in only):
            self._add(1, Page("1", both=alone and info[0].hindi_share > 0.1, first=True))         # a cover, instructions, or already the first questions
        for p in text if len(info) > 1 else info:
            n = p.index + 1
            if p.kind != "text" or only and n not in only:
                continue
            sides = self._sides(p) if p.script != "english" or alone else None
            if sides:                                             # the left column in one language, the right column in the other
                self._add(n, Page(f"{n}:{sides['english']}", f"{n}:{sides['hindi']}"))
            elif not alone and p.script in ("english", "mixed"):
                j = twin_of(info, p.index)
                self._add(n, Page(str(n), str(j + 1) if j is not None else None))
            elif alone and (both or p.hindi_share < 0.75):
                self._add(n, Page(str(n), both=True))
            else:
                self.only_hindi.append(n)

        cut = [n for n in self.twins if len(column_boxes(self.picture(str(n)))) > 1]
        if len(self.twins) > 3 and len(cut) < 0.3 * len(self.twins):                              # a paper in one column: two lists side by side are not columns
            for n in cut:
                img = self.picture(str(n)); img.__dict__["one_column"] = True; forget(img)

    def _add(self, n, page):
        self.pages.append(page); self.twins[n] = page.twin

    def _turned(self, img, ways):
        """A page photographed on its side or upside down, turned the way in which most question numbers are found."""
        return max((img.rotate(w, expand=True) for w in ways), key=lambda t: len(find_questions(prepare(t))))

    def _sides(self, p):
        img = self.picture(str(p.index + 1))
        w, h = img.size
        if len(column_boxes(img)) < 2:
            return None
        half = {side: look_at_page(img.crop((int(w * a), 0, int(w * b), h))) for side, a, b in (("left", 0, 0.5), ("right", 0.5, 1))}
        other, hindi = sorted(half, key=lambda s: half[s].hindi_share)
        clear = half[other].kind == half[hindi].kind == "text" and half[other].hindi_share < 0.2 and half[hindi].hindi_share > 0.6
        return {"english": other, "hindi": hindi} if clear else None

    def picture(self, name):
        i = int(name) - 1
        if i not in self.straight:
            self.straight[i] = img = prepare(self.images[i])
            if (lines := ragged_left(img)) > 0.5 or not find_questions(img):
                turned = prepare(img.rotate(180, expand=True))                       # numbers and lines have to speak for it: a page that is read on its head comes back with x_2 for x squared
                more = len(find_questions(turned)) - len(find_questions(img))
                if more > 2 or more > 0 and lines > 0.5:
                    self.straight[i] = turned
        return self.straight[i]


def _both_after_all(layout, readings, plan):
    """Do pages that were taken for English also print Hindi? The plain reading of two of them tells. It is needed in any case, so this costs nothing."""
    names = [p.name for p in layout.pages if not p.both and ":" not in p.name and not p.first]
    if not names or not plan.twice:
        return False
    try:
        return all(two_languages(a["text"]) for a in readings.ask([Look(n, prompts.PLAIN, None, plan.side) for n in names[len(names) // 2:][:2]]))
    except KeyError:                                              # not on file: an older run, which did not ask
        return False


def _in_writing_too(pages, answers):
    """The pages on which it was not clear that this paper is answered in writing. They are gone through again, now knowing it; the readings of the whole page are on file."""
    asked = {p.name: answers[p.name]["questions"] for p in pages}
    sure = [k for k, qs in asked.items() if any(q.get("written") for q in qs)]
    choice = [k for k, qs in asked.items() if k not in sure and sum(len(q["options"]) > 2 for q in qs) > 1]
    return [replace(p, written=True) for p in pages if asked[p.name] and p.name not in sure + choice] if len(sure) > max(1, 2 * len(choice)) else []


def remove_overlap(questions):
    """A crop can repeat the stem, then the previous question, then the full stem.
    Require both printed numbers, answer labels and an exact repeated prefix.
    """
    for q in questions:
        n = q.get("printed") or q["n"]
        if not isinstance(n,int) or n<=1 or not q.get("doubts"):
            continue
        text = q["text"]
        dup = re.search(rf"(?ms)\A(.{{30,}}?)\n{n-1}\.\s+.*?^\(a\).*?^\(b\).*?^{n}\.\s+(\1.*)\Z",text)
        if dup:
            q["text"] = dup[2]
            q.setdefault("witness",[]).append("Removed overlapping print from the preceding question.")


def make_exam(images, readings, plan=Plan(), only=None, title="Practice exam", minutes=120, minus="1/3", log=lambda *a: None):
    """images: all pages of the paper. Returns (exam, facts about the run)."""
    t = time.time()
    layout = Layout(images, only)
    readings.picture = layout.picture
    if _both_after_all(layout, readings, plan):
        layout = Layout(images, only, both=True)
        readings.picture = layout.picture
    log(f"{len(images)} pages: {len(layout.pages)} to read, {sum(p.twin is not None for p in layout.pages)} of them with the same questions in Hindi beside them")
    before = len(readings.known)
    number = lambda name: int(name.partition(":")[0])
    answers = convert(layout.pages, readings, plan)
    unclear = _in_writing_too(layout.pages, answers)
    if unclear:
        answers = {**answers, **convert(unclear, readings, plan)}
    result = {number(k): v for k, v in answers.items()}
    chosen = pages_with_questions(result)
    hindi = {k for k in map(number, filter(None, layout.twins.values()))} if isinstance(layout.twins, dict) else set()
    follows = lambda a, b: all(k in hindi for k in range(a + 1, b))      # no page is missing in between
    questions = join_pages([{"page": k, "questions": result[k]["questions"], "follows": i > 0 and follows(chosen[i - 1], k)} for i, k in enumerate(chosen)])
    remove_overlap(questions)
    facts = {"pages": len(images), "read": chosen, "without_questions": [k for k in result if k not in chosen], "only_hindi": layout.only_hindi if chosen and not all(layout.twins.values()) else [],
             "twins": layout.twins, "questions": len(questions), "not_sure": [q["n"] for q in questions if q.get("doubts")],
             "looks": len(readings.known) - before, "seconds": round(time.time() - t, 1)}
    too_small = {number(k): v["height"] for k, v in answers.items() if "height" in v}
    facts.update(not_read=sorted(too_small), notes=notes_on_print(too_small, questions))
    return {"title": title, "kicker": "Practice exam", "minutes": minutes, "minus": minus, "footer": FOOTER, "notes": facts["notes"], "questions": questions}, facts


def notes_on_print(too_small, questions):
    """What everybody has to know about the scan, in plain sentences."""
    out, better = [], "A new scan with 200 dots per inch or more will help."
    if too_small:
        pages = sorted(too_small)
        out.append(f"{'Page' if len(pages) == 1 else 'Pages'} {listing(pages)} of the scan could not be read. A line of print there is only {max(too_small.values())} pixels high, and a machine would make things up. {better}")
    coarse = sum(any(d["why"] == COARSE for d in q.get("doubts", [])) for q in questions)
    if coarse:
        out.append(f"This scan is very coarse. In {'all' if coarse == len(questions) else coarse} questions letters and digits may be wrong. {better}")
    return out


def pages_with_questions(result):
    """Covers, instructions and pages for rough work hold no questions. A page of questions without options counts
    when its numbers go on from the page before, or when the whole paper is of that kind."""
    choice = {k for k, v in result.items() if any(q["n"] is not None and (len(q["options"]) >= 2 or "Statement" in q["text"]) for q in v["questions"])}
    out, last, before = [], None, None
    for k, v in result.items():
        numbers = [q["n"] + goes_on(q) for q in v["questions"] if q["n"] is not None]      # 1.(d) follows 1.(c)
        if k in choice or numbers and (not choice or last is not None and last < numbers[0] <= last + 3 or any(q.get("written") for q in v["questions"])):
            out.append(k); last = max(q["n"] for q in v["questions"] if q["n"] is not None)
        elif not numbers and out and out[-1] == before and open_end(result[before]["questions"]) and any(len(q["text"].split()) > 8 for q in v["questions"]):
            out.append(k)                                         # nothing but the rest of a question from the page before
        before = k
    return out


def open_end(questions):
    """Does the page end with a question that is answered in words? It may go on overleaf."""
    last = [q for q in questions if q["n"] is not None][-1:]
    return bool(last) and not any(last[0]["options"].values())


def nothing_found(facts):
    return " ".join(facts["notes"]) or "No questions were found on these pages." + (" The paper is printed in Hindi only; the model reads English." if facts["only_hindi"] else "")


def main():
    ap = argparse.ArgumentParser(prog="boltaparcha", description=__doc__.split("\n")[0])
    ap.add_argument("paper", help="PDF, picture, or folder with pictures")
    ap.add_argument("-o", "--out", default="exam.html")
    ap.add_argument("--server", help="address of the model, for example http://localhost:8000/v1; leave it out to replay the readings on file")
    ap.add_argument("--model", default="patram", help="name of the model on the server")
    ap.add_argument("--key", default=os.environ.get("MODEL_KEY", "none"), help="access key of the server, if it wants one")
    ap.add_argument("--title", default=""); ap.add_argument("--minutes", type=int, default=120); ap.add_argument("--minus", default="1/3")
    ap.add_argument("--pages", help="for example 2-9,12"); ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--check-all", action="store_true", help="read every question twice, not only the doubtful ones")
    a = ap.parse_args()
    base = os.path.splitext(a.out)[0]
    if not 1 <= a.minutes <= 600:
        ap.error("Choose a practice time between 1 and 600 minutes.")
    try:
        readings = checked_book(a.paper, base, Server(a.server, a.model, a.key, a.threads) if a.server else None, a.model)
        images = pictures(a.paper)
        selected = page_numbers(a.pages, len(images))
        if not selected or min(selected)<1 or max(selected)>len(images):
            raise ValueError(f"Choose pages between 1 and {len(images)}.")
    except (ValueError, OSError) as exc:
        ap.error(str(exc))
    title = a.title or os.path.splitext(os.path.basename(a.paper))[0].replace("_", " ").replace("-", " ")
    try:
        exam, facts = make_exam(images, readings, Plan(look_again="all") if a.check_all else Plan(), selected, title, a.minutes, a.minus, log=lambda *x: print(*x, file=sys.stderr))
    except KeyError as exc:
        ap.error(f"Replay is incomplete. Use --server with the same paper to fill gaps. {exc}")
    except (RuntimeError,ValueError) as exc:
        ap.error(str(exc))
    if not exam["questions"]:
        sys.exit(nothing_found(facts))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(build(exam))
    with open(base + ".json", "w", encoding="utf-8", newline="\n") as f:
        json.dump({**exam, "facts": facts}, f, ensure_ascii=False, indent=1)
    print(f"{a.out}: {facts['questions']} questions, {len(facts['not_sure'])} with a warning{': ' + ', '.join(map(str, facts['not_sure'])) if facts['not_sure'] else ''}; {facts['looks']} looks in {facts['seconds']} s")
    for note in facts["notes"]:
        print(note)
    if facts["without_questions"]:
        print("Pages without questions, left out:", ", ".join(map(str, facts["without_questions"])))


if __name__ == "__main__":
    main()
