"""Derive the headline counts and paired paper-level intervals from the scored rows."""
from collections import Counter
import json
from pathlib import Path
import score
from boltaparcha.compare import judge, tokens

ROOT = Path(__file__).resolve().parents[1]
LABELS = {"test": "Revisited", "photos": "Simulated photos", "fresh": "New MCQ", "others": "Mostly written"}
READERS = {"chrome": "Chrome", "windows": "Windows", "olmocr": "olmOCR 2",
           "patram_plain": "Patram once", "patram_full": "Bolta Parcha, frozen",
           "patram_review": "After audit", "patram-4bit_full": "4-bit, frozen"}


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf8"))


def summary(rows):
    n = len(rows)
    levels = Counter(r["level"] for r in rows)
    silent = sum(r["sure"] and r["level"] == "wrong" for r in rows)
    warned = sum(not r["sure"] for r in rows)
    return dict(n=n, papers=len({r["paper"] for r in rows}), pages=len({r["page"] for r in rows}),
                right=levels["right"], pct=round(100*levels["right"]/n, 1), slip=levels["slip"],
                wrong=levels["wrong"], silent=silent, warned=warned, caught=levels["wrong"]-silent,
                right_warned=sum(not r["sure"] and r["level"]=="right" for r in rows),
                slip_warned=sum(not r["sure"] and r["level"]=="slip" for r in rows),
                marks=sum(bool(r["marks"]) for r in rows), marked=sum(r["marks"] is not None for r in rows),
                complete_pages=sum(all(r["level"]=="right" for r in rows if r["page"]==page)
                                   for page in {r["page"] for r in rows}))


def paired(a, b):
    # One resampled unit = one source paper. Both systems see exactly the same draw.
    assert [(r["page"],r["n"],r["letter"]) for r in a] == [(r["page"],r["n"],r["letter"]) for r in b]
    out = {}
    for name, test in (("right", lambda r: r["level"]=="right"),
                       ("silent", lambda r: r["level"]=="wrong" and r["sure"])):
        rows = [dict(paper=x["paper"], diff=int(test(y))-int(test(x))) for x,y in zip(a,b)]
        diff = lambda r:r["diff"]
        out[name] = [round(v,1) for v in (score.pct(rows,diff), *score.interval(rows,diff))]
    return out


def placement(name, reader, rows):
    """Additional diagnostic. Can a student get to the text and the choices by number?"""
    levels={(r["page"],r["n"],r["letter"]):r["level"] for r in rows}
    placed=options=letters=numbered=extra=placed_warned=0
    for page, _ in score.load_set(name):
        questions=load(f"eval/key/{page}.json")["questions"]
        out=score.load_output(reader,page)
        if not out or "questions" not in out:
            return None
        numbers=[q["n"] for q in questions if q["n"]]
        # Count numbers outside the key as well as a second occurrence of the same number.
        # Continuations without a number are evaluated with the rest of the page.
        extra+=sum((Counter(q["n"] for q in out["questions"] if q["n"])-Counter(set(numbers))).values())
        passage=""
        for q in questions:
            if q["n"] is None: continue
            passage=q.get("before") or passage
            matches=[x for x in out["questions"] if (x["n"] or 0)==q["n"]]
            opts={k:v for k,v in q["options"].items() if v and not v.strip().startswith("[figure]")}
            letters+=len(opts)
            if len(matches)!=1:continue
            numbered+=1
            item=matches[0]
            passed=sum(k in item.get("options",{}) and
                       judge(v,tokens(item["options"][k]))["level"]=="right" for k,v in opts.items())
            options+=passed
            said=tokens(score.spoken({"questions":[item]}))
            if (levels[page,q["n"],q.get("letter","")]=="right" and passed==len(opts) and
                    score.fairest(q,said,numbers,passage)["level"]=="right"):
                placed+=1
                placed_warned+=int(not item.get("sure",True))
    return dict(unique=numbered,placed=placed,placed_warned=placed_warned,options=options,letters=letters,extra=extra)


def record(name, result):
    if not result:
        raise ValueError("No readings for "+name)
    systems={s:summary(rows) for s,rows in result.items()}
    for s in ("patram_full","patram_plain"):
        if s not in systems or not all(r["read"] for r in result[s]):
            raise RuntimeError("Incomplete replay: "+name+" "+s)
    pair = paired(result["patram_plain"],result["patram_full"])
    if "patram_review" in result:
        assert all(a["sure"] or not b["sure"]
                   for a,b in zip(result["patram_full"],result["patram_review"]))
    extra={}
    if name in ("others","fresh"):
        for k in ("patram_plain","patram_full","patram_review","patram-4bit_full"):
            if k not in result: continue
            extra[k]=placement(name,k,result[k])
            if name=="others":
                extra[k]["written"]=summary([r for r in result[k] if r["kind"].startswith("In writing")])
    quant=paired(result["patram_full"],result["patram-4bit_full"]) if "patram-4bit_full" in result else None
    return {"systems":systems, "difference_pp":pair,"navigation":extra,"quant_pp":quant}


def archive():
    urls={r["url"] for r in load("study/official_papers.json") if r["url"].lower().endswith(".pdf")}
    records=[json.loads(line) for line in (ROOT/"study/silent_papers.jsonl").read_text(encoding="utf8").splitlines()]
    ok=[r for r in records if "error" not in r]
    assert len({r["url"] for r in records if r["url"] in urls})==len(records)
    return dict(links=len(urls),drawn=len(records),opened=len(ok),no_text=sum(r["pages_with_text"]==0 for r in ok),
                tagged=sum(r["tagged"] for r in ok))


def report(results):
    audit=archive()
    site=load("eval/others.json")
    outside=site["not_on_the_practice_site"]
    assert site["papers_on_the_official_pages"]==audit["links"]
    print("Archive links outside one site's listed exam categories, estimated from titles:",
          outside,"of",audit["links"],f'({100*outside/audit["links"]:.0f}%)')
    sources=[p["sha256"] for name in ("test","others","fresh","practice") for p in load(f"eval/{score.SETS[name]}")["papers"]]
    if len(set(sources))!=len(sources):
        raise ValueError("Duplicate source PDF in the target or practice sets")
    print("Distinct target PDFs excluding practice and photo variants:",sum(len(load(f"eval/{score.SETS[k]}")["papers"]) for k in ("test","others","fresh")))
    print("Archive audit (unique PDF links, not unique exams):", audit)
    first=load("eval/first_look.json")
    print("Historical snapshot, rerun at commit", first["commit"])
    score.table(["First look, %","Right","Silent","Warned"],
                [[READERS[k] if k!="patram_full" else "Initial converter",v["right"],v["silent"],v["told"]]
                 for k,v in first["clean"].items() if k in READERS and k!="patram-4bit_full"],"first")
    lines=[]
    for name,d in results.items():
        for k,title in READERS.items():
            if k not in d["systems"]:continue
            s=d["systems"][k]
            marks=f"{s['marks']}/{s['marked']}" if s['marked'] else "-"
            lines.append([LABELS[name],title,s["n"],s["right"],s["pct"],s["slip"],s["silent"],s["warned"],s["caught"],marks,
                          f"{s['complete_pages']}/{s['pages']}"])
    score.table(["Set","Reader","Items","Right","Right %","Slips","Silent","Warned","Wrong & warned","Marks","All items right, pages"],lines,"counts")
    nav=[]
    written=[]
    for name,d in results.items():
        for k,v in d.get("navigation",{}).items():
            if not v:continue
            n=d["systems"][k]["n"]
            nav.append([LABELS[name],READERS[k],n,v["unique"],v["placed"],f'{v["options"]}/{v["letters"]}',v["extra"]])
            if "written" in v:
                w=v["written"]
                written.append([READERS[k],w["n"],w["right"],w["slip"],w["silent"],w["warned"],w["caught"],f'{w["marks"]}/{w["marked"]}'])
    score.table(["Set","Reader","Items","Unique number match","Right and placed","Options under correct letter","Extra numbers"],nav,"navigation")
    score.table(["Written items only","Items","Right","Slips","Silent","Warned","Wrong and warned","Marks"],written,"written")
    def interval(v):
        return f"{v[0]:+.1f} [{v[1]:+.1f}, {v[2]:+.1f}]"
    score.table(["Frozen minus one pass, percentage points","Right [95% interval]","Silent [95% interval]"],
                [[LABELS[k],interval(d["difference_pp"]["right"]),interval(d["difference_pp"]["silent"])] for k,d in results.items()],"paired")
    score.table(["4-bit minus 16-bit, percentage points","Right [95% interval]","Silent [95% interval]"],
                [[LABELS[k],interval(d["quant_pp"]["right"]),interval(d["quant_pp"]["silent"])] for k,d in results.items() if d["quant_pp"]],"quant")
    warnings=[]
    for name,d in results.items():
        if name not in ("fresh","others"):continue
        for k in ("patram_plain","patram_full","patram-4bit_full","olmocr","patram_review"):
            if k not in d["systems"]:continue
            s=d["systems"][k]
            for measure,right,rw in [("Page",s["right"],s["right_warned"])]+(
                    [("Placed",d["navigation"][k]["placed"],d["navigation"][k]["placed_warned"])] if d["navigation"].get(k) else []):
                cells=[right-rw,rw,s["n"]-right-s["warned"]+rw,s["warned"]-rw]
                assert min(cells)>=0 and sum(cells)==s["n"]
                warnings.append([LABELS[name],READERS[k],measure,*cells])
    score.table(["Set","Reader","Test","Match, quiet","Match, warned","Mismatch, quiet","Mismatch, warned"],warnings,"warnings")
    sample=load("eval/sample-time.json")
    prices=load("eval/speed.json")["prices"]
    sample["usd"]=round(prices[sample["machine"]]["usd_per_hour"]*sample["seconds"]/3600,3)
    sample["inr"]=round(sample["usd"]*sample["inr_per_usd"])
    print("Separate warm 4-bit model-paper run. INR is an illustrative exchange assumption:", sample)
    return dict(archive=audit,first=first,sets=results,sample=sample)
