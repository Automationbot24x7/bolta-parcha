"""The starter for machines without Docker, tried on made-up starters of several kinds. No model, no graphics card: python tests/test_serve.py"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "runs")]
import serve
if os.name == "nt":
    # Use the shell and cygpath from Git for Windows together. The WSL launcher
    # also calls itself bash.exe but cannot open these native Windows paths.
    import shutil
    binary = shutil.which("git")
    if binary:
        tools = os.path.abspath(os.path.join(os.path.dirname(binary), "..", "usr", "bin"))
        if os.path.isfile(os.path.join(tools, "cygpath.exe")):
            os.environ["PATH"] = tools + os.pathsep + os.environ["PATH"]

TWO_STEPS = '''#!/usr/bin/env bash
set -euo pipefail
GPU=${1:?gpu}; PORT=${2:?port}; HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); CKPT=$(cd "${3:-$HERE/..}" && pwd)
IMAGE=example/reader:v0.30.0; SITE=/usr/local/lib/python3.12/dist-packages/vllm; NAME="reader-${GPU}-${USER}"; WORK=$(mktemp -d)
docker run --rm -v "$WORK:/out" -v "$HERE:/patch:ro" --entrypoint bash "$IMAGE" -c "
set -e
mkdir -p /out/model_executor/models
cp $SITE/model_executor/models/registry.py /out/model_executor/models/
VLLM_SITE=/out python3 /patch/register_arch.py"
docker run -d --name "$NAME" --gpus "\\"device=${GPU}\\"" --ipc=host -v "$CKPT:/model:ro" -v "$HERE:/patch:ro" \\
  -v "$HERE/patched.py:$SITE/model_executor/models/patram15.py:ro" -v "$WORK/model_executor/models/registry.py:$SITE/model_executor/models/registry.py:ro" \\
  -e HOME=/tmp -p ${PORT}:8000 --entrypoint bash "$IMAGE" -c "
exec vllm serve /model \\
  --served-model-name patram --port 8000 --dtype bfloat16 --max-model-len 32768 \\
  --limit-mm-per-prompt '{\\"image\\": 5, \\"video\\": 0}' --chat-template /patch/template.jinja --trust-remote-code"
'''
REGISTER = """import os, pathlib
f = pathlib.Path(os.environ["VLLM_SITE"]) / "model_executor/models/registry.py"; f.write_text(f.read_text() + " and the new one"); print("registered")"""

STARTERS = {
    "files prepared first, the command inside a script": TWO_STEPS,
    "files laid over vLLM": '''#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL_DIR="${MODEL_DIR:-$HERE/..}"; PORT="${PORT:-8000}"; IMAGE="${IMAGE:-example/reader:v0.30.0}"
docker rm -f patram >/dev/null 2>&1 || true
docker run -d --name patram --gpus '"device=0"' --ipc=host -p "${PORT}:8000" -e HF_HUB_OFFLINE=1 \\
  -v "$MODEL_DIR":/model:ro \\
  -v "$HERE/patched.py":/usr/local/lib/python3.12/dist-packages/vllm/model_executor/models/patram15.py:ro \\
  -v "$HERE/register_arch.py":/usr/local/lib/python3.12/dist-packages/vllm/model_executor/models/registry_extra.py:ro \\
  -v "$HERE/template.jinja":/templates/template.jinja:ro \\
  "$IMAGE" --model /model --served-model-name patram --trust-remote-code --chat-template /templates/template.jinja --max-model-len 32768 --dtype bfloat16 --limit-mm-per-prompt '{"image": 4}'
until curl -sf "http://localhost:$PORT/health"; do sleep 5; done
''',
    "a program of its own": '''#!/bin/bash
D=$(dirname "$(readlink -f "$0")")
exec docker run --rm --gpus=all --shm-size=8g --entrypoint python3 --mount type=bind,source=$D,target=/patch -v $D/..:/weights example/reader:0.30.0 /patch/register_arch.py serve /weights --tensor-parallel-size=1 --host 0.0.0.0 --port 8000
''',
}


def native(path):
    """Only for trying this on Windows, where the shell has names of its own for folders."""
    return subprocess.run(["cygpath", "-m", path], capture_output=True, text=True).stdout.strip() if os.name == "nt" else path


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in STARTERS.items():
            model = os.path.join(tmp, name.replace(" ", "_")); patch = os.path.join(model, "vllm_patch"); os.makedirs(patch)
            for f in ("patched.py", "register_arch.py", "template.jinja"):
                open(os.path.join(patch, f), "w").write(REGISTER if text is TWO_STEPS and f == "register_arch.py" else f)
            open(os.path.join(patch, "launch_vllm.sh"), "w", newline="\n").write(text)
            package = os.path.join(tmp, "vllm"); os.makedirs(os.path.join(package, "model_executor", "models"), exist_ok=True)
            for f in ("patram15.py", "registry.py"):
                open(os.path.join(package, "model_executor", "models", f), "w").write("as it came")
                if os.path.exists(os.path.join(package, "model_executor", "models", f + ".before")):
                    os.remove(os.path.join(package, "model_executor", "models", f + ".before"))
            a = serve.settings(["--model", model, "--cards", "2", "--dtype", "float16", "--max-model-len", "16384", "--port", "8123"])
            plans = [serve.understand(r) for r in serve.recorded(os.path.join(patch, "launch_vllm.sh"), {"MODEL_DIR": model.replace("\\", "/")}, ("0", "8123", model.replace("\\", "/")))]
            for p in plans:
                p["mounts"] = [(native(source), inside) for source, inside in p["mounts"]]
            *before, plan = plans
            for step in before:
                assert serve.prepare(step, package.replace("\\", "/")) == "registered"
            here, notes = serve.lay_out(plan, package)
            cmd = serve.command(plan, here, a); line = " ".join(cmd)
            assert serve.version_of(plan["image"]) == "0.30.0", plan
            assert "/model " not in line + " " and "/weights" not in line and "/patch/" not in line and "/templates/" not in line and "/patch/template" not in line.replace("vllm_patch", ""), line
            for want in ("--tensor-parallel-size 2", "--dtype float16", "--max-model-len 16384", "--port 8123", "--served-model-name patram", '--limit-mm-per-prompt {"image": 1, "video": 0}'):
                assert line.count(want) == 1 and line.count(want.split()[0]) == 1, (want, line)
            if text is TWO_STEPS:
                assert cmd[:3] == ["vllm", "serve", native(subprocess.run(["bash", "-c", 'cd "$0" && pwd', model.replace("\\", "/")], capture_output=True, text=True).stdout.strip())] and len(notes) == 2 and cmd[-1] and "exec" not in cmd, line
                assert open(os.path.join(package, "model_executor", "models", "registry.py")).read() == "as it came and the new one"
                assert plan["env"]["HOME"] == "/tmp"
            elif name.startswith("files"):
                assert cmd[:2] == ["vllm", "serve"] and len(notes) == 2 and "--trust-remote-code" in cmd, line
                assert open(os.path.join(package, "model_executor", "models", "patram15.py")).read() == "patched.py"
                assert open(os.path.join(package, "model_executor", "models", "patram15.py.before")).read() == "as it came"
                assert plan["env"]["HF_HUB_OFFLINE"] == "1"
            else:
                assert cmd[0] == sys.executable and cmd[1].endswith("register_arch.py") and os.path.exists(cmd[1]) and cmd[2] == "serve", line
            print(f"{name}: right")


if __name__ == "__main__":
    main()
