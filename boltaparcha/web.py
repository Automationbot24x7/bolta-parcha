"""The converter as a web page: give a scanned paper, get the practice exam.

  python -m boltaparcha.web --server http://localhost:8000/v1         then open http://localhost:8080

Papers are read one after the other. The uploaded files are deleted as soon as the exam is made.
"""
from __future__ import annotations

import argparse, json, os, re, shutil, tempfile, threading, time, traceback, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .__main__ import PICTURES, make_exam, nothing_found, pictures
from .player import FOOTER, build, count, fill_page
from .readings import Readings, Server

STAGES = {"read": "Reading the columns", "hindi": "Comparing with the Hindi pages", "close": "Looking closer where something is not sure"}
MOST = 200 * 2 ** 20


class Desk:
    """The papers that wait, the one that is being read, and the ones that are ready."""

    def __init__(self, folder, engine):
        self.folder, self.engine, self.jobs, self.turn = folder, engine, {}, threading.Lock()
        os.makedirs(folder, exist_ok=True)

    def new(self, title, minutes, minus):
        job = uuid.uuid4().hex[:12]
        self.jobs[job] = {"title": title.strip()[:120] or "Practice exam", "minutes": max(1, min(600, int(re.sub(r"\D", "", minutes) or 120))), "minus": minus if re.fullmatch(r"\d+(\.\d+)?(\s*/\s*\d+)?", minus.strip()) else "1/3",
                          "files": tempfile.mkdtemp(prefix="paper-"), "n": 0, "says": "Waiting for the files.", "part": 0, "done": False}
        return job

    def take(self, job, name, data):
        j, end = self.jobs[job], os.path.splitext(name)[1].lower()
        if end not in PICTURES + (".pdf",):
            raise ValueError("Please give a PDF or pictures (png, jpg, tif, webp).")
        j["n"] += 1
        with open(os.path.join(j["files"], f"{j['n']:04d}{end}"), "wb") as f:
            f.write(data)

    def start(self, job):
        self.jobs[job]["says"] = "Another paper is being read. Yours is next." if self.turn.locked() else "Looking at the pages."
        threading.Thread(target=self._run, args=(job,), daemon=True).start()

    @staticmethod
    def _told(j, kind, done, all_):
        """The progress in words and as a part of the path. A second look at a Hindi page belongs to the closer looks: nobody hears the work go backwards."""
        stage = j["stage"] = max(list(STAGES).index(kind), j.get("stage", 0))
        first, width = ((5, 55), (60, 15), (75, 20))[stage]
        j.update(says=f"{list(STAGES.values())[stage]}: {done} of {all_}.", part=max(j["part"], first + round(width * done / all_)))

    def _run(self, job):
        j = self.jobs[job]
        with self.turn:
            t = time.time()
            try:
                j["says"] = "Looking at the pages."
                images = [i for f in sorted(os.listdir(j["files"])) for i in pictures(os.path.join(j["files"], f))]
                name = self._name(j["title"])
                readings = Readings(os.path.join(self.folder, name + ".readings.jsonl"), self.engine)
                readings.report = lambda kind, done, all_: self._told(j, kind, done, all_)
                exam, facts = make_exam(images, readings, title=j["title"], minutes=j["minutes"], minus=j["minus"])
                if not exam["questions"]:
                    raise ValueError(nothing_found(facts))
                with open(os.path.join(self.folder, name + ".html"), "w", encoding="utf-8", newline="\n") as f:
                    f.write(build(exam))
                with open(os.path.join(self.folder, name + ".json"), "w", encoding="utf-8", newline="\n") as f:
                    json.dump({**exam, "facts": facts}, f, ensure_ascii=False, indent=1)
                j.update(paper=self.paper(name), says=f"{count(facts['questions'], 'question')} from {count(len(facts['read']), 'page')} in {_words(time.time() - t)}. " + " ".join([_sure(facts["not_sure"]), *facts["notes"]]))
            except Exception as e:
                if not isinstance(e, ValueError):
                    traceback.print_exc()
                j["error"] = str(e) if isinstance(e, ValueError) else f"The model did not answer as expected ({type(e).__name__}). Is the server running?"
            finally:
                shutil.rmtree(j["files"], ignore_errors=True)
                j["done"] = True

    def _name(self, title):
        base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "paper"
        name, k = base, 1
        while os.path.exists(os.path.join(self.folder, name + ".readings.jsonl")):
            k += 1; name = f"{base}-{k}"
        return name

    def paper(self, name):
        with open(os.path.join(self.folder, name + ".json"), encoding="utf-8") as f:
            d = json.load(f)
        few = len(d["facts"]["not_sure"])
        return {"id": name, "title": d["title"], "facts": f"{count(len(d['questions']), 'question')}, " + ("none needed a warning" if not few else f"{few} with a warning")}

    def papers(self):
        names = [f[:-5] for f in os.listdir(self.folder) if f.endswith(".json") and os.path.exists(os.path.join(self.folder, f[:-5] + ".html"))]
        return [self.paper(n) for n in sorted(names, key=lambda n: -os.path.getmtime(os.path.join(self.folder, n + ".json")))]


def _sure(numbers):
    if not numbers:
        return "No question needed a warning."
    return ("One question has" if len(numbers) == 1 else f"{len(numbers)} questions have") + " a part that is not sure: " + ", ".join(map(str, numbers)) + ". You will hear a warning there."


def _words(seconds):
    m, s = divmod(round(seconds), 60)
    return " ".join(x for x in (count(m, "minute") if m else "", count(s, "second") if s or not m else "") if x)


class Page(BaseHTTPRequestHandler):
    desk: Desk = None

    def log_message(self, *a): pass

    def _send(self, body, kind="application/json; charset=utf-8", code=200, **headers):
        body = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)).encode()
        self.send_response(code)
        for k, v in {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", **{k.replace("_", "-"): v for k, v in headers.items()}}.items():
            self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)

    def _asked(self):
        u = urlparse(self.path)
        return u.path, {k: v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items()}

    def do_GET(self):
        path, q = self._asked()
        m = re.fullmatch(r"/papers/([a-z0-9-]+)\.html", path)
        if path == "/":
            self._send(fill_page("convert.html", footer=FOOTER), "text/html; charset=utf-8")
        elif path == "/papers":
            self._send(self.desk.papers())
        elif path == "/job" and q.get("job") in self.desk.jobs:
            self._send(self._state(q["job"]))
        elif m and os.path.exists(os.path.join(self.desk.folder, m.group(1) + ".html")):
            with open(os.path.join(self.desk.folder, m.group(1) + ".html"), "rb") as f:
                self._send(f.read(), "text/html; charset=utf-8", **({"Content_Disposition": f'attachment; filename="{m.group(1)}.html"'} if "save" in q else {}))
        else:
            self._send("There is nothing at this address.", "text/plain; charset=utf-8", 404)

    def do_POST(self):
        path, q = self._asked()
        size, origin = int(self.headers.get("Content-Length") or 0), self.headers.get("Origin")
        if origin and urlparse(origin).netloc != self.headers.get("Host"):              # another web page may not send papers here
            return self._send("Not from this page.", "text/plain; charset=utf-8", 403)
        if size > MOST:
            return self._send("This file is larger than 200 MB.", "text/plain; charset=utf-8", 413)
        data = self.rfile.read(size)
        try:
            if path == "/new":
                return self._send({"job": self.desk.new(q.get("title", ""), q.get("minutes", ""), q.get("minus", ""))})
            if q.get("job") in self.desk.jobs and path == "/file":
                self.desk.take(q["job"], q.get("name", ""), data)
                return self._send({"ok": True})
            if q.get("job") in self.desk.jobs and path == "/go":
                self.desk.start(q["job"])
                return self._send(self._state(q["job"]))
        except ValueError as e:
            return self._send(str(e), "text/plain; charset=utf-8", 400)
        self._send("There is nothing at this address.", "text/plain; charset=utf-8", 404)

    def _state(self, job):
        return {k: v for k, v in self.desk.jobs[job].items() if k in ("says", "part", "done", "error", "paper")}


def main():
    ap = argparse.ArgumentParser(prog="boltaparcha.web", description=__doc__.split("\n")[0])
    ap.add_argument("--server", required=True, help="address of the model, for example http://localhost:8000/v1")
    ap.add_argument("--model", default="patram"); ap.add_argument("--key", default=os.environ.get("MODEL_KEY", "none")); ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--host", default="127.0.0.1", help="0.0.0.0 to let other computers in"); ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--folder", default="papers", help="where the finished exams are kept")
    a = ap.parse_args()
    Page.desk = Desk(a.folder, Server(a.server, a.model, a.key, a.threads))
    print(f"Open http://localhost:{a.port} in a browser. Finished exams are kept in {os.path.abspath(a.folder)}. Stop with Ctrl+C.", flush=True)
    ThreadingHTTPServer((a.host, a.port), Page).serve_forever()


if __name__ == "__main__":
    main()
