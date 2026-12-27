"""Every number of this project, from one command.

  python evaluate.py                                      replays what the models answered (kept in eval/readings) and prints all tables.
                                                          Once dependencies are installed, no GPU or download is needed.
  python evaluate.py --live http://localhost:8000/v1      reads the 80 test pages again with your own server, then prints the same tables.
                                                          Needs the page pictures: python eval/get_pages.py fetches the papers from the official site.
                                                          --steps full --clean asks only the complete converter, on the clean scans.
  python evaluate.py --errors patram_full [--photos]      every wrong question of one system, with what was printed and what was read

Nothing is taken over from an earlier run: the converter is run again on the stored answers of the model, its result is
written to eval/outputs, and then every system is judged by the same function against the same typed key.
"""
import argparse, glob, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "eval"), os.path.join(HERE, "runs")]
import copies, score, evidence
from boltaparcha.convert import STEPS, Plan, convert
from boltaparcha.readings import Readings, Server
from run_pipeline import page_list, pictures, save

READ = os.path.join(HERE, "eval", "readings")


def replay(which, photos, engine=None, pages=None, model="patram", steps=STEPS):
    """The converter, step by step, on the stored answers of one model. Returns the names of the written systems."""
    path = os.path.join(READ, model, which + ("-photos" if photos else "") + ".jsonl")
    if not os.path.exists(path) and engine is None:
        return []
    book, done = Readings(path, engine, pictures(pages, photos) if pages else None), []
    for plan in steps:
        try:
            res = convert(page_list(which), book, plan)
        except KeyError as e:                              # this step was not run with this model
            print(f"({model}, {which}{', photos' if photos else ''}: step '{plan.name}' is not on file: {e})")
            continue
        name = f"{model}_{plan.name}"
        save(res, os.path.join(HERE, "eval", "outputs_photos" if photos else "outputs", name))
        done.append(name)
    return done


def on_file(name):
    path = os.path.join(HERE, "eval", name)
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


def print_speed():
    """Speed and cost of the runs behind the tables above (written by runs/, see eval/speed.json)."""
    d = on_file("speed.json")
    if not d:
        return
    print("SPEED AND COST" + f": {d['what']}\n")
    lines = []
    for r in d["runs"]:
        per_hour = d["prices"][r["machine"]]["usd_per_hour"]
        pages_hour = 3600 * r["pages"] / r["seconds"]
        lines.append([r["name"] + {"plain": ", one plain look at each page"}.get(r.get("plan"), ""), r["machine"], f"{r['weights_gb']:.1f}", f"{pages_hour / 60:.1f}", f"{r['one_page_seconds']:.0f}", f"{r['looks'] / r['pages']:.1f}", f"{1000 * per_hour / pages_hour:.2f}"])
    score.table(["reader", "machine", "GB of weights", "pages per minute", "seconds for one page alone", "looks per page", "US$ per 1,000 pages"], lines, "speed")
    for k, p in d["prices"].items():
        print(f"{k}: US$ {p['usd_per_hour']} per hour, {p['source']}, looked up {p['date']}")
    print()


def print_public():
    """olmOCR-bench, the parts that are nearest to exam papers, judged by its official script (runs/score_public.sh)."""
    d = on_file("public.json")
    if not d:
        return
    parts = d["parts"]
    print("PUBLIC BENCHMARK: olmOCR-bench, tests passed in %\n")
    lines = [[r["name"]] + [f"{100 * r['passed'][p] / parts[p]['tests']:.1f}" if "passed" in r else f"{r['percent'][p]:.1f}" for p in parts] + [r["source"]] for r in d["systems"]]
    score.table(["system"] + [f"{p['name']} ({p['tests']})" for p in parts.values()] + ["who measured"], lines, "public")


def write_readme():
    """Regenerate the evidence appendix without rewriting the narrative."""
    import re
    path = os.path.join(HERE, "eval", "RESULTS.md"); text = open(path, encoding="utf-8").read()
    for name, head, lines in score.TABLES:
        rows = [head, ["---"] + ["---:"] * (len(head) - 1)] + [[re.sub(r"^  \\+ ", "&nbsp;&nbsp;+ ", str(c)) for c in x] for x in lines]
        body = "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in rows)
        text = re.sub(rf"(<!-- table: {name} -->\n).*?(<!-- end -->)", lambda m: m.group(1) + body + "\n" + m.group(2), text, flags=re.S)
    open(path, "w", encoding="utf-8", newline="\n").write(text); print("eval/RESULTS.md now holds these tables.")


def scored(which, photos, systems):
    """Select fresh outputs explicitly. The previous score call may have been for photos."""
    score.OUTPUTS = "outputs_photos" if photos else "outputs"
    pages = score.load_set(which)
    for name in ("windows", "chrome", "windows_cols", "tesseract", "olmocr"):
        if all(score.load_output(name, p) is not None for p, _ in pages):
            systems.append(name)
    return score.main(["--only", ",".join(systems)] + ["--photos"] * photos +
                      (["--" + which] if which != "test" else []))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--live", help="address of a server with Patram, for example http://localhost:8000/v1"); ap.add_argument("--model", default="patram", help="its name on that server")
    ap.add_argument("--pages", default=os.path.join(HERE, "data", "pages"), help="folder with the page pictures (only for --live)")
    ap.add_argument("--readme", action="store_true", help="also write the tables into eval/RESULTS.md"); ap.add_argument("--errors"); ap.add_argument("--photos", action="store_true"); ap.add_argument("--practice", action="store_true"); ap.add_argument("--others", action="store_true", help="only the second set: 20 pages of other exams, most of them answered in writing"); ap.add_argument("--fresh", action="store_true", help="only the fresh set: 24 pages of new papers")
    ap.add_argument("--steps", help="with --live: only these steps, separated by commas, for example plain,full"); ap.add_argument("--clean", action="store_true", help="with --live: leave out the pages made to look like photos")
    ap.add_argument("--json", help="write counts, costs and tables to this file")
    ap.add_argument("--no-copies", action="store_true", help="skip the separate damaged-copy experiment")
    ap.add_argument("--require-complete", action="store_true", help="fail if release evidence is missing")
    a = ap.parse_args()
    if a.errors:
        which = "practice" if a.practice else "others" if a.others else "fresh" if a.fresh else "test"
        model, _, step = a.errors.partition("_")
        if model in ("patram","patram-4bit"):
            plans = [p for p in [*STEPS, Plan("review")] if p.name==step]
            if not plans or not replay(which,a.photos,model=model,steps=plans):
                ap.error("No saved readings for this step and set.")
        return score.main(["--errors", a.errors] + ["--photos"] * a.photos + ["--practice"] * a.practice + ["--others"] * a.others + ["--fresh"] * a.fresh)
    t, which = time.time(), "practice" if a.practice else "others" if a.others else "fresh" if a.fresh else "test"
    full = which == "test" and not a.live
    sets = [(which, False)]
    if which in ("test","practice") and not (a.live and a.clean):
        sets.append((which,True))
    if full:
        sets.extend([("fresh",False),("others",False)])
    results = {}
    score.TABLES.clear()
    for subset, photos in sets:
        steps = [p for p in STEPS if subset in ("test","practice") or p.name in ("plain","full")]
        if a.live:
            done = replay(subset, photos, Server(a.live, a.model, threads=8), a.pages, "live",
                          [Plan() if p.name=="full" else p for p in steps if not a.steps or p.name in a.steps.split(",")])
            if not done:
                ap.error("No matching steps were run.")
        else:
            done = replay(subset, photos, steps=steps + [Plan("review")])
            done += replay(subset, photos, model="patram-4bit", steps=[STEPS[-1]])
        rows = scored(subset,photos,done)
        if not a.live and subset != "practice":
            results["photos" if photos else subset] = evidence.record(subset,rows)
    report = {}
    if full:
        report = evidence.report(results)
        print_speed()
        print_public()
        if not a.no_copies:
            copies.main()
    if a.require_complete:
        if not full or a.no_copies or len(results)!=4:
            ap.error("Run the full offline evaluation for a release check.")
        for subset, d in results.items():
            missing = set(evidence.READERS) - set(d["systems"])
            if missing:
                raise ValueError(f"{subset}: missing {missing}")
        if not any("Patram" in r["name"] for r in on_file("public.json")["systems"]):
            raise ValueError("Patram benchmark is missing")
        assert len(next(lines for k,h,lines in score.TABLES if k=="copies"))==len(copies.COPIES)
    if a.json:
        report["sets"] = results
        report["tables"] = {k: [h,*lines] for k,h,lines in score.TABLES}
        with open(a.json,"w",encoding="utf8") as f:
            json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(f"All tables printed in {time.time() - t:.0f} s.")
    if a.readme:
        write_readme()


if __name__ == "__main__":
    main()
