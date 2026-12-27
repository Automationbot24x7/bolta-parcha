"""Comparison: olmOCR-2-7B-1025 (Ai2, Apache 2.0), an open 7B model trained for exactly this job.
Used as its makers describe: whole page, longest side 1288 pixels, their own prompt, retry when the output does not end."""
import argparse, glob, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "eval")]
from PIL import Image

PROMPT = ("Attached is one page of a document that you must process. "
          "Just return the plain text representation of this document as if you were reading it naturally. Convert equations to LateX and tables to HTML.\n"
          "If there are any figures or charts, label them with the following markdown syntax ![Alt text describing the contents of the figure](page_startx_starty_width_height.png)\n"
          "Return your output as markdown, with a front matter section on top specifying values for the primary_language, is_rotation_valid, rotation_correction, is_table, and is_diagram parameters.")


def fit(img, side=1288):
    k = side / max(img.size)
    return img.convert("RGB").resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--names", required=True, help="file with one page id per line"); ap.add_argument("--single", type=int, default=6)
    ap.add_argument("--photos", action="store_true")
    a = ap.parse_args()
    from engine import Engine, gpu_info
    os.makedirs(a.out, exist_ok=True)
    names = [x.strip() for x in open(a.names) if x.strip()]
    eng = Engine("allenai/olmOCR-2-7B-1025")
    print("loaded in", eng.load_seconds, "s on", gpu_info(), flush=True)
    def picture(n):
        img = Image.open(os.path.join(a.pages, n + ".jpg"))
        if a.photos:
            from make_photos import photo
            img = photo(img, n)
        return fit(img)
    jobs = [(picture(n), PROMPT) for n in names]
    eng.read(jobs[:1], max_tokens=32)                                      # warm-up, not timed
    single = [eng.read([j])[0] for j in jobs[: a.single]]                   # one page at a time: response time
    t = time.time(); res = eng.read(jobs, max_tokens=4096); wall = time.time() - t
    for temp in (0.2, 0.5, 0.8):
        again = [i for i, r in enumerate(res) if r["stop"] == "length"]
        if not again:
            break
        for i, r in zip(again, eng.read([jobs[i] for i in again], max_tokens=4096, temperature=temp)):
            if r["stop"] != "length":
                res[i] = {**r, "retry_temperature": temp}
    for n, r in zip(names, res):
        r["raw"] = r["text"]; r["text"] = re.sub(r"^---\n.*?\n---\n?", "", r["text"], count=1, flags=re.S)
        json.dump(r, open(os.path.join(a.out, n + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    info = {"model": "allenai/olmOCR-2-7B-1025", "gpu": gpu_info(), "dtype": "float16", "load_seconds": eng.load_seconds, "pages": len(names),
            "batch_wall_seconds": round(wall, 1), "pages_per_minute": round(60 * len(names) / wall, 2),
            "one_page_seconds": [r["batch_seconds"] for r in single], "not_ended": sum(r["stop"] == "length" for r in res)}
    json.dump(info, open(os.path.join(a.out, "_run.json"), "w"), indent=1); print(info, flush=True)


if __name__ == "__main__":
    main()
