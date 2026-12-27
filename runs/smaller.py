"""Make the 8-bit and the 4-bit version of the model, so that it fits one 16 GB card.

  python runs/smaller.py /tmp/patram /tmp/patram-8bit W8A16
  python runs/smaller.py /tmp/patram /tmp/patram-4bit W4A16

Only the weights of the language part get smaller. The part that looks at the page, the word table, the norms and the
last layer keep their 16 bits. Needs `pip install llmcompressor` (best in an environment of its own); no pictures, no
training data: the weights are rounded in groups as they are. 3 to 5 minutes.
"""
import glob, json, os, shutil, sys

KEEP = ["re:.*lm_head.*", "re:.*vision.*", "re:.*adapter.*", "re:.*wte.*", "re:.*embed.*", "re:.*ln_f.*", "re:.*norm.*"]


def main(source, target, scheme):
    from llmcompressor import model_free_ptq
    model_free_ptq(model_stub=source, save_directory=target, scheme=scheme, ignore=KEEP, max_workers=1, device="cuda:0" if scheme.startswith("W4") else "cpu")
    for f in glob.glob(os.path.join(source, "*")):                       # code, templates, the starter
        name = os.path.basename(f)
        if os.path.isdir(f):
            shutil.copytree(f, os.path.join(target, name), dirs_exist_ok=True)
        elif not f.endswith(".safetensors") and not os.path.exists(os.path.join(target, name)):
            shutil.copy(f, target)
    how = json.load(open(os.path.join(target, "config.json"))).get("quantization_config", {})
    print(scheme, f"{sum(os.path.getsize(f) for f in glob.glob(os.path.join(target, '*.safetensors'))) / 1e9:.2f} GB of weights", json.dumps(how)[:300])


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
