"""Start Patram as a server on a machine without Docker: a free cloud notebook, a rented card.

  python runs/serve.py --model bharatgenai/Patram1.5-7B --cards 2                      two 16 GB cards, 16-bit weights
  python runs/serve.py --model /tmp/patram-4bit --cards 1 --max-model-len 8192         one 16 GB card, weights from runs/smaller.py
  python runs/serve.py --model ... --show                                              only print what would be started

The model brings its own starter, vllm_patch/launch_vllm.sh. It starts vLLM in a Docker container and lays its patch files over
the ones in there. Free notebooks have no Docker, so we let that starter run against a stand-in for `docker` that only writes down
what it is told, and then do the same thing without a container: the same vLLM version, the same patch files in the same places,
the same settings, except for those given here. The model's own files are used as they are and are not part of this repository.
"""
import argparse, importlib.metadata, importlib.util, json, os, re, shlex, shutil, signal, subprocess, sys, tempfile, time, urllib.request

WITH_VALUE = {"-v", "--volume", "--mount", "-e", "--env", "--env-file", "-p", "--publish", "--name", "--gpus", "--ipc", "--shm-size", "--entrypoint", "-w", "--workdir", "--network", "--net",
              "--runtime", "--restart", "-u", "--user", "-m", "--memory", "--ulimit", "--cpus", "--device", "--platform", "--pull", "-l", "--label", "--log-driver", "--log-opt", "--cap-add", "--security-opt", "--hostname", "-h", "--add-host", "--cpuset-cpus", "--pid"}


def recorded(starter, env, given=()):
    """Every `docker run` of the starter, as lists of words. The last one is the server, those before prepare files. Nothing is started."""
    with tempfile.TemporaryDirectory() as tmp:
        fake, book = os.path.join(tmp, "docker"), os.path.join(tmp, "calls")
        with open(fake, "w", newline="\n") as f:
            f.write('#!/bin/sh\nfor a in "$@"; do printf "%s\\001" "$a"; done >> "$BP_CALLS"\nprintf "\\002" >> "$BP_CALLS"\n')
        os.chmod(fake, 0o755)
        env = {"USER": "user", **os.environ, **env, "PATH": tmp + os.pathsep + os.environ["PATH"], "BP_CALLS": book.replace("\\", "/")}
        try:
            r = subprocess.run([shutil.which("bash") or "sh", os.path.basename(starter), *given], cwd=os.path.dirname(starter), env=env, capture_output=True, text=True, timeout=30)
            said = r.stdout + r.stderr
        except subprocess.TimeoutExpired:                        # it waits for a container that never comes
            said = ""
        calls = open(book, encoding="utf-8").read().split("\2")[:-1] if os.path.exists(book) else []
    calls = [c.split("\1")[:-1] for c in calls]
    runs = [c for c in calls if c and c[0] in ("run", "create")]
    if not runs:
        raise SystemExit(f"{starter} did not start a container. It said:\n{said[-1500:]}")
    return [r[1:] for r in runs]


def understand(words):
    """The parts of a `docker run`: files laid into the container, environment, image, program, its settings."""
    mounts, env, program, i = [], {}, None, 0
    while i < len(words) and words[i].startswith("-"):
        name, eq, value = words[i].partition("=")
        if not eq and name in WITH_VALUE:
            i += 1; value = words[i]
        elif not eq and re.fullmatch(r"-[ep][^-].*|-v[^-].*", name):
            name, value = name[:2], name[2:]
        if name in ("-v", "--volume"):
            m = re.match(r"((?:[A-Za-z]:)?[^:]+):([^:]+)", value); mounts.append(m.groups())
        elif name == "--mount":
            d = dict(x.partition("=")[::2] for x in value.split(","))
            mounts.append((d.get("source") or d.get("src"), d.get("target") or d.get("dst") or d.get("destination")))
        elif name in ("-e", "--env"):
            k, _, v = value.partition("="); env[k] = v if _ else os.environ.get(k, "")
        elif name == "--entrypoint":
            program = value
        i += 1
    return {"mounts": mounts, "env": env, "image": words[i], "program": program, "args": words[i + 1:]}


def prepare(plan, package):
    """A container that only prepares files: its script is run here, with the paths of this machine."""
    if os.path.basename(plan["program"] or "") not in ("bash", "sh") or "-c" not in plan["args"]:
        raise SystemExit(f"This step of the starter is not understood: {plan['program']} {plan['args']}")
    here = {inside: source for source, inside in plan["mounts"]}
    script = plan["args"][plan["args"].index("-c") + 1]
    here.update({m: package for m in re.findall(r"/usr/[\w./-]*(?:site|dist)-packages/vllm", script)})
    script = re.sub(r"(?<![\w/.-])python3?(?=\s)", lambda m: shlex.quote(sys.executable.replace("\\", "/")), outside(script, here))
    r = subprocess.run([shutil.which("bash") or "sh", "-c", script], capture_output=True, text=True, env={**os.environ, **{k: outside(v, here) for k, v in plan["env"].items()}})
    if r.returncode:
        raise SystemExit(f"Preparing the files failed:\n{r.stdout[-800:]}\n{r.stderr[-1500:]}")
    return r.stdout.strip()


def lay_out(plan, package, really=True):
    """Put the patch files where the container would have had them; returns how paths inside the container are called out here."""
    here, notes = {}, []
    for source, inside in plan["mounts"]:
        m = re.search(r"(?:site|dist)-packages/vllm/(.+)$", inside)
        if m:
            target = os.path.join(package, *m.group(1).split("/")); notes.append(f"{os.path.basename(source)} -> vllm/{m.group(1)}")
            if really:
                if os.path.exists(target) and not os.path.exists(target + ".before"):
                    shutil.copy(target, target + ".before")
                os.makedirs(os.path.dirname(target), exist_ok=True); shutil.copy(source, target)
            here[inside] = target
        else:
            here[inside] = source
    return here, notes


def outside(text, here):
    for inside in sorted(here, key=len, reverse=True):
        text = re.sub(re.escape(inside.rstrip("/")) + r"(?=/|$|[\s'\"=,;])", lambda m: here[inside].rstrip("/"), text)
    return text


def set_to(args, name, value):
    """The settings of the server with one of them changed or added."""
    out, i, short = [], 0, {"--tensor-parallel-size": "-tp"}.get(name)
    while i < len(args):
        if args[i] in (name, short):
            i += 2 if i + 1 < len(args) and not args[i + 1].startswith("--") else 1; continue
        if args[i].startswith(name + "="):
            i += 1; continue
        out.append(args[i]); i += 1
    return out + ([name] if value is True else [name, str(value)])


def version_of(image):
    m = re.search(r":v?(\d+\.\d+\.\d+)", image)
    return m.group(1) if m else None


def command(plan, here, a):
    args = [outside(x, here) for x in plan["args"]]
    program = plan["program"].split() if plan["program"] else []
    if program and os.path.basename(program[0]) in ("bash", "sh") and "-c" in args:       # the server's command stands inside a script
        words = shlex.split(args[args.index("-c") + 1].replace("\\\n", " "), comments=True)
        at = next((i for i in range(len(words) - 1) if os.path.basename(words[i]) == "vllm" and words[i + 1] == "serve"), None)
        if at is not None:
            program, args = ["vllm", "serve"], words[at + 2:]
    if not program and args and os.path.basename(args[0]) in ("vllm", "python", "python3", "bash", "sh"):
        program, args = [args[0]], args[1:]
    if program and os.path.basename(program[0]) in ("python", "python3"):
        program[0] = sys.executable
    if (program and os.path.basename(program[0]) in ("bash", "sh")) or not args:
        return (program or ["vllm", "serve"]) + args                    # a whole script: left as it is
    changes = {"--tensor-parallel-size": a.cards, "--dtype": a.dtype, "--max-model-len": a.max_model_len, "--gpu-memory-utilization": a.memory, "--max-num-seqs": a.at_once, "--max-num-batched-tokens": a.batch_tokens, "--port": a.port,
               "--limit-mm-per-prompt": '{"image": 1, "video": 0}', "--served-model-name": a.name}
    for k, v in changes.items():
        if v not in (None, ""):
            args = set_to(args, k, v)
    return (program or ["vllm", "serve"]) + args


def start(a, log):
    """Start the server; returns the process as soon as it answers."""
    folder = a.model
    if not os.path.isdir(folder):
        from huggingface_hub import snapshot_download
        folder = snapshot_download(a.model)
    starter = next((os.path.join(d, f) for d, _, fs in os.walk(folder) for f in fs if f == "launch_vllm.sh"), None)
    env = {**os.environ, "VLLM_WORKER_MULTIPROC_METHOD": "spawn"}
    if starter:
        given = {"MODEL": folder, "MODEL_DIR": folder, "MODEL_PATH": folder, "PORT": str(a.port)}
        *before, plan = [understand(r) for r in recorded(starter, given, ("0", str(a.port), folder))]; want = version_of(plan["image"])
        have = importlib.metadata.version("vllm") if importlib.util.find_spec("vllm") else None
        if want and have != want and not a.show:
            print(f"The starter wants vLLM {want}, here is {have}. Installing {want}.", flush=True)
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", f"vllm=={want}"], check=True)
        spec = importlib.util.find_spec("vllm")
        for step in before if spec and not a.show else []:
            print("The starter prepares:", prepare(step, spec.submodule_search_locations[0]), flush=True)
        here, notes = lay_out(plan, spec.submodule_search_locations[0] if spec else "vllm", really=not a.show)
        env.update({k: outside(v, here) for k, v in plan["env"].items()})
        cmd = command(plan, here, a)
        if program_needs_model(cmd, folder, here):
            cmd = put_model(cmd, folder)
        print("\n".join(["The model's own patch files:"] + ["  " + n for n in notes]), flush=True)
    else:                                                                # a model that vLLM knows by itself
        cmd = command({"args": [folder, "--trust-remote-code"], "program": None}, {}, a)
    print("Starting:", " ".join(json.dumps(x) if re.search(r"[\s{}]", x) else x for x in cmd), flush=True)
    if a.show:
        return None
    t = time.time(); p = subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT)
    while True:
        try:
            names = [m["id"] for m in json.load(urllib.request.urlopen(f"http://localhost:{a.port}/v1/models", timeout=5))["data"]]
            break
        except Exception:
            if p.poll() is not None:
                raise SystemExit(f"The server stopped with code {p.returncode}. Its last words are in {log.name}")
            time.sleep(3)
    print(f"Ready after {time.time() - t:.0f} s: http://localhost:{a.port}/v1 with the model '{names[0]}'", flush=True)
    return p


def program_needs_model(cmd, folder, here):
    """True when the starter names the model as it is called on the model site, not as a folder."""
    return "bharatgenai/" in " ".join(cmd) and os.path.isdir(folder)


def put_model(cmd, folder):
    return [folder if re.fullmatch(r"bharatgenai/[\w.-]+", x) else x for x in cmd]


def settings(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--model", required=True, help="folder with the weights, or the model's name on Hugging Face")
    ap.add_argument("--name", default="patram", help="what the server calls the model"); ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--cards", type=int, help="over how many graphics cards the model is spread"); ap.add_argument("--dtype", help="float16 for cards without bfloat16, such as the T4")
    ap.add_argument("--max-model-len", type=int); ap.add_argument("--memory", type=float, default=0.93); ap.add_argument("--at-once", type=int, default=8)
    ap.add_argument("--batch-tokens", type=int, default=4096, help="a full page is up to 3,680 tokens and must fit into one step; small cards start with only 2,048")
    ap.add_argument("--log", default="server.log"); ap.add_argument("--show", action="store_true", help="only print the command")
    return ap.parse_args(argv)


if __name__ == "__main__":
    a = settings()
    with open(a.log, "w", encoding="utf-8") as log:
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))             # whoever stops this program stops the server too
        p = start(a, log)
        if p:
            try:
                p.wait()
            except KeyboardInterrupt:
                pass
            finally:
                p.terminate()
