"""The whole tool on our sample scan, with a model that reads without a mistake: python tests/test_tool.py"""
import json, os, shutil, sys, tempfile, threading, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ideal import ROOT, S, Ideal, Knowing
from http.server import ThreadingHTTPServer
from boltaparcha import web
from boltaparcha.__main__ import make_exam, pictures

SCAN = os.path.join(ROOT, "sample", "model-paper-scan.pdf")


def look(exam, facts):
    qs = {q["n"]: q for q in exam["questions"]}
    assert sorted(qs) == list(range(1, 25)), sorted(qs)
    assert facts["not_sure"] == [], [(q["n"], q["doubts"]) for q in exam["questions"] if q["doubts"]]
    assert qs[7]["options"]["c"] == "2 4 1 3" and "| A. Force | 1. pascal |" in qs[7]["text"], qs[7]
    assert all("January" in qs[n]["shared"]["text"] for n in (10, 11, 12)) and qs[13]["shared"] is None and all(len(qs[n]["options"]) == 4 for n in qs), "shared parts"
    assert "resistor" in qs[13]["figure"]


if __name__ == "__main__":
    t, folder = time.time(), tempfile.mkdtemp(prefix="try-")
    exam, facts = make_exam(pictures(SCAN), Knowing(os.path.join(folder, "x.jsonl"), Ideal()), title="Model paper")
    look(exam, facts)
    print(f"from the scan to the exam: right, {facts['looks']} looks, {time.time() - t:.0f} s without the model")

    web.Readings = Knowing                                        # and the same through the web page
    web.Page.desk = web.Desk(os.path.join(folder, "papers"), Ideal())
    srv = ThreadingHTTPServer(("127.0.0.1", 0), web.Page); base = f"http://127.0.0.1:{srv.server_port}"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ask = lambda path, data=None: json.load(urllib.request.urlopen(urllib.request.Request(base + path, data)))
    job = ask("/new?title=Model+paper&minutes=30&minus=1/3", b"")["job"]
    ask(f"/file?job={job}&name=scan.pdf", open(SCAN, "rb").read()); state = ask(f"/go?job={job}", b"")
    said = []
    while not state["done"]:
        if state["says"] not in said: said.append(state["says"])
        time.sleep(0.05); state = ask(f"/job?job={job}")
    assert "error" not in state, state
    page = urllib.request.urlopen(f"{base}/papers/{state['paper']['id']}.html").read().decode()
    assert page.count('<section class="q') == 24 and ask("/papers")[0]["title"] == "Model paper"
    print("through the web page: right.", " / ".join(said[:2] + said[-1:]), "/", state["says"])
    srv.shutdown(); shutil.rmtree(folder, ignore_errors=True)
