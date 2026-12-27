"""Every look the model takes at a page is written down, so that all results can be recomputed without a graphics card.

A Look says which page, which part of it and which prompt. `Readings` keeps the answers in one JSON-lines file.
With an engine it asks the model for what is missing; without one it replays and complains when something is not there.
"""
from __future__ import annotations

import base64, hashlib, io, json, math, os, time, urllib.error, urllib.request
from dataclasses import dataclass

from PIL import Image

from . import prompts as P


@dataclass(frozen=True)
class Look:
    page: str                    # name of the page
    prompt: str
    box: tuple | None = None     # part of the page in pixels, None for the whole page
    side: int = 0                # shortest side of the enlarged picture in pixels, 0 for as it is
    max_tokens: int = 4096
    temperature: float = 0.0

    @property
    def key(self):
        what = json.dumps([self.page, self.prompt, self.box, self.side, self.max_tokens, self.temperature])
        return hashlib.sha1(what.encode()).hexdigest()[:16]


class Readings:
    def __init__(self, path, engine=None, picture=None, cap=0):
        """path: the JSON-lines file. engine: has .read(jobs, max_tokens, temperature). picture: page name -> PIL picture.
        cap: most pixels a picture may have, 0 for no limit (many models shrink larger pictures by themselves)."""
        self.path, self.engine, self.picture, self.cap = path, engine, picture, cap
        self.known, self.pages, self.report = {}, {}, None         # report(kind, done, all) is called while the model works
        if os.path.exists(path):
            for line in open(path, encoding="utf-8"):
                if line.strip():
                    d = json.loads(line)
                    (self.pages if "geometry" in d else self.known)[d["key"]] = d

    def _write(self, rows):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(self.path, "a", encoding="utf-8", newline="\n") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    def geometry(self, page):
        """Columns and question places of a page, measured once from the picture and then remembered.
        "7:left" and "7:right" are the halves of page 7 when it prints the same questions in two languages side by side."""
        from .locate import MEASURE
        page, _, side = page.partition(":")
        if page not in self.pages or self.pages[page]["geometry"].get("measure") != MEASURE and self.picture is not None:
            if self.picture is None:
                raise KeyError(f"page {page} was never measured, and there is no picture to measure")
            from .locate import extents, find_questions, printed_lines
            from .pages import column_boxes, forget
            img = self.picture(page)
            row = {"key": page, "geometry": {"measure": MEASURE, "size": list(img.size), "columns": [list(b) for b in column_boxes(img)], "extents": extents(img),
                                             "spots": [[s.column, *s.box] for s in find_questions(img)], "lines": printed_lines(img)}}
            forget(img)
            self.pages[page] = row
            self._write([row])
        return one_side(self.pages[page]["geometry"], side) if side else self.pages[page]["geometry"]

    def cut(self, look: Look) -> Image.Image:
        img = self.picture(look.page.partition(":")[0])
        if look.box:
            img = img.crop(look.box)
        if look.side and min(img.size) < look.side:
            k = min(look.side / min(img.size), 2600 / max(img.size))
            if k > 1:
                img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
        if self.cap and img.width * img.height > self.cap:
            k = (self.cap / (img.width * img.height)) ** 0.5
            img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
        return img

    def ask(self, looks: list[Look]) -> list[dict]:
        missing = {l.key: l for l in looks if l.key not in self.known}
        if missing and self.engine is None:
            l = next(iter(missing.values()))
            raise KeyError(f"{len(missing)} readings are not on file, for example page {l.page}: {l.prompt[:60]}...")
        groups = {}
        for l in missing.values():
            groups.setdefault((l.max_tokens, l.temperature), []).append(l)
        done = 0
        def one_more():
            nonlocal done
            done += 1; self.report(kind, done, len(missing))
        if self.report and missing:
            kind = max(KINDS, key=[_kind(l) for l in missing.values()].count)
            self.report(kind, 0, len(missing)); self.engine.each = one_more
        for (max_tokens, temperature), group in groups.items():
            answers = self.engine.read([(self.cut(l), l.prompt) for l in group], max_tokens=max_tokens, temperature=temperature)
            rows = [{"key": l.key, "page": l.page, "box": l.box, "side": l.side, "prompt": l.prompt[:70], **a} for l, a in zip(group, answers)]
            for r in rows:
                self.known[r["key"]] = r
            self._write(rows)
        return [self.known[l.key] for l in looks]


KINDS = ("read", "hindi", "close")


def _kind(look):
    return "hindi" if look.prompt.startswith((P.NUMBERS[:40], P.NUMBERS_ONE[:60])) else "read" if look.prompt.startswith((P.PLAIN, P.TEXT_PAGE[:40], P.TEXT_COLUMN[:40])) else "close"


def one_side(g, side):
    keep = [c for c, b in enumerate(g["columns"]) if (b[0] + b[2] < g["size"][0]) == (side == "left")]
    new = {c: i for i, c in enumerate(keep)}
    return {**g, "columns": [g["columns"][c] for c in keep], "extents": [g["extents"][c] for c in keep], "lines": [g["lines"][c] for c in keep],
            "spots": [[new[s[0]], *s[1:]] for s in g["spots"] if s[0] in new]}


# ------------------------------------------------------------------------------------------------ engines

def picture_url(img, quality=0):
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=quality) if quality else img.save(buf, "PNG")
    return f"data:image/{'jpeg' if quality else 'png'};base64," + base64.b64encode(buf.getvalue()).decode()


def message(img, prompt):
    return [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": picture_url(img)}}, {"type": "text", "text": prompt}]}]


def unsure_tokens(pairs, below=0.9):
    """[(token text, probability)] to [[place in the text, token, probability]] for the tokens the model was not sure about."""
    out, at = [], 0
    for tok, p in pairs:
        if p < below and tok.strip():
            out.append([at, tok, round(p, 3)])
        at += len(tok)
    return out


class Server:
    """Any vLLM or other server that speaks the usual chat interface: Server("http://localhost:8000/v1", "patram")."""

    def __init__(self, url, model, key="none", threads=4):
        self.url, self.model, self.api_key, self.threads = url.rstrip("/"), model, key, threads
        self.each = lambda: None                                  # called after every answer
        self.answered = self.failed = 0

    def _one(self, job, max_tokens, temperature):
        body = {"model": self.model, "messages": message(*job), "max_tokens": max_tokens, "temperature": temperature, "seed": 0, "logprobs": True}
        t = time.time(); d, trouble = self._send(body)
        if d is None and self._room(trouble):                     # a server with little room: let it write as much as still fits
            del body["max_tokens"]; d, trouble = self._send(body)
        self.each()
        if d is None:                                             # this one picture cannot be read: the converter will find ink without words there
            self.failed += 1
            if self.failed > 3 and not self.answered:
                raise RuntimeError(f"The server refuses every page. It says: {trouble[:300]}")
            return {"text": "", "stop": "refused", "tokens_in": None, "tokens_out": 0, "seconds": round(time.time() - t, 2), "low": [], "trouble": trouble[:300]}
        self.answered += 1; c, u = d["choices"][0], d.get("usage", {})
        pairs = [(x["token"], math.exp(x["logprob"])) for x in ((c.get("logprobs") or {}).get("content") or [])]
        return {"text": c["message"]["content"] or "", "stop": c.get("finish_reason"), "tokens_in": u.get("prompt_tokens"), "tokens_out": u.get("completion_tokens"),
                "seconds": round(time.time() - t, 2), "low": unsure_tokens(pairs)}

    @staticmethod
    def _room(trouble):
        return "context length" in trouble or "max_tokens" in trouble or "maximum model length" in trouble

    def _send(self, body):
        """The answer and "", or None and what the server said when it refused this request. A server that does not answer at all is asked four times."""
        req = urllib.request.Request(self.url + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"})
        for wait in (2, 6, 15, None):
            try:
                return json.load(urllib.request.urlopen(req, timeout=900)), ""
            except urllib.error.HTTPError as e:
                said = e.read().decode("utf-8", "replace")
                if e.code in (400, 413, 422):
                    return None, said
                trouble = f"{e.code}: {said[:300]}"
            except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
                trouble = str(e)
            if wait is None:
                raise RuntimeError(f"No answer from {self.url} ({trouble}). Is the server running?")
            time.sleep(wait)

    def read(self, jobs, max_tokens=4096, temperature=0.0):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(self.threads) as pool:
            return list(pool.map(lambda j: self._one(j, max_tokens, temperature), jobs))


def drive(flows, readings: Readings):
    """Run many page flows side by side. A flow is a generator that yields lists of Looks and gets the answers back;
    all open questions of one round go to the model together, so that the graphics card is always full."""
    flows = list(flows)
    results, waiting = [None] * len(flows), {}
    for i, f in enumerate(flows):
        _step(i, f, None, waiting, results)
    while waiting:
        order = list(waiting)
        looks = [l for i in order for l in waiting[i]]
        answers = iter(readings.ask(looks))
        now, waiting = waiting, {}
        for i in order:
            _step(i, flows[i], [next(answers) for _ in now[i]], waiting, results)
    return results


def _step(i, flow, value, waiting, results):
    try:
        waiting[i] = flow.send(value)
    except StopIteration as end:
        results[i] = end.value
