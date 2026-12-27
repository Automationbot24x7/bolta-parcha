"""A public benchmark, so that the reading itself can be compared with published numbers:
olmOCR-bench (Ai2, ODC-BY 1.0, https://huggingface.co/datasets/allenai/olmOCR-bench), the parts that are nearest to exam papers.

  python runs/read_public.py --model bharatgenai/Patram1.5-7B --out /tmp/bench --name patram          needs a graphics card
  sh runs/score_public.sh /tmp/bench                                                                  official scoring script, no card

One picture, one prompt, one answer per page: this measures the model alone, not our converter.
"""
import argparse, glob, io, json, os, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from boltaparcha.pdf import pages, rendered
SUBSETS = {"old_scans_math": "old_scans_math.jsonl", "multi_column": "multi_column.jsonl", "tables": "table_tests.jsonl"}
PROMPT = ("Convert this page to Markdown in natural reading order. Write every formula in LaTeX, inline formulas between $ signs and separate formulas between $$ signs. "
          "Write tables as HTML tables. Leave out running heads, page numbers and footers. Copy the text exactly, do not add anything.")


def fetch(out, subsets):
    from huggingface_hub import snapshot_download
    want = [f"bench_data/{SUBSETS[s]}" for s in subsets] + [f"bench_data/pdfs/{s}/*" for s in subsets]
    src = snapshot_download("allenai/olmOCR-bench", repo_type="dataset", allow_patterns=want)
    shutil.copytree(os.path.join(src, "bench_data"), out, dirs_exist_ok=True)


def picture(pdf, side):
    page = pages(pdf)[0]
    return rendered(page, 72 * side / max(page.get_size())).convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True); ap.add_argument("--name", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--subsets", default=",".join(SUBSETS)); ap.add_argument("--side", type=int, default=1800)
    ap.add_argument("--prompt", default="ours", help="ours, or olmocr for the prompt olmOCR 2 was trained with"); ap.add_argument("--max-tokens", type=int, default=6000)
    from engine import add_settings, gpu_info, reader
    add_settings(ap); a = ap.parse_args()
    subsets = a.subsets.split(",")
    fetch(a.out, subsets)
    from read_olmocr import PROMPT as OLMOCR
    ask = OLMOCR if a.prompt == "olmocr" else PROMPT
    eng = reader(a)
    log = {"model": a.model, "gpu": gpu_info(), "side": a.side, "prompt": a.prompt, "subsets": {}}
    for s in subsets:
        files = sorted(glob.glob(os.path.join(a.out, "pdfs", s, "*.pdf")))
        os.makedirs(os.path.join(a.out, a.name, s), exist_ok=True)
        t, ended = time.time(), 0
        for i in range(0, len(files), 64):
            part = files[i: i + 64]
            for f, r in zip(part, eng.read([(picture(f, a.side), ask) for f in part], max_tokens=a.max_tokens)):
                text = r["text"]
                if a.prompt == "olmocr" and text.startswith("---"):
                    text = text.split("\n---", 1)[-1].lstrip("\n")
                ended += r["stop"] != "length"
                with open(os.path.join(a.out, a.name, s, os.path.basename(f)[:-4] + "_pg1_repeat1.md"), "w", encoding="utf-8") as g:
                    g.write(text)
        log["subsets"][s] = {"pages": len(files), "seconds": round(time.time() - t, 1), "not_ended": len(files) - ended}
        print("subset done", s, log["subsets"][s], flush=True)
        json.dump(log, open(os.path.join(a.out, a.name, "_run.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
