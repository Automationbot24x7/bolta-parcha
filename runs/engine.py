"""Run a model inside this process with vLLM: give it pictures and prompts, get texts, times and doubtful tokens back.
Used the same way for every model we compare, so that speed numbers can be compared too."""
from __future__ import annotations

import math, os, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from boltaparcha.readings import message, unsure_tokens


class Engine:
    def __init__(self, model, dtype="float16", max_model_len=16384, gpus=None, batch=8, **extra):
        from vllm import LLM
        import torch
        t = time.time()
        self.llm = LLM(**{**dict(model=model, dtype=dtype, tensor_parallel_size=gpus or torch.cuda.device_count(), max_model_len=max_model_len, max_num_seqs=batch,
                                 gpu_memory_utilization=0.93, limit_mm_per_prompt={"image": 1, "video": 0}, trust_remote_code=True, seed=0), **extra})      # no memory set aside for films
        self.load_seconds = round(time.time() - t, 1)

    def read(self, jobs, max_tokens=4096, temperature=0.0, **sampling):
        """jobs: list of (picture, prompt). Returns a list of dicts in the same order."""
        from vllm import SamplingParams
        params = SamplingParams(temperature=temperature, max_tokens=max_tokens, logprobs=1, seed=0, **sampling)
        t = time.time()
        outs = self.llm.chat([message(img, prompt) for img, prompt in jobs], params)
        wall, res = time.time() - t, []
        for o in outs:
            c = o.outputs[0]
            pairs = [(lp[tid].decoded_token or "", math.exp(lp[tid].logprob)) for tid, lp in zip(c.token_ids, c.logprobs or [])]
            res.append({"text": c.text, "stop": c.finish_reason, "tokens_in": len(o.prompt_token_ids), "tokens_out": len(c.token_ids),
                        "batch_seconds": round(wall, 2), "batch_size": len(jobs), "low": unsure_tokens(pairs)})
        return res


def reader(a):
    """What the command line asks for: a server that is already running (--server), or the model inside this process."""
    if getattr(a, "server", ""):
        from boltaparcha.readings import Server
        eng = Server(a.server, a.served_as, threads=a.batch); eng.load_seconds = None
        return eng
    return Engine(a.model, dtype=a.dtype, batch=a.batch, max_model_len=a.max_model_len)


def add_settings(ap, batch=8):
    ap.add_argument("--server", default="", help="address of a running server, for example http://localhost:8000/v1 (see runs/serve.py); without it the model runs inside this process")
    ap.add_argument("--served-as", default="patram", help="the model's name on that server"); ap.add_argument("--batch", type=int, default=batch, help="how many pictures are read at the same time")
    ap.add_argument("--dtype", default="float16"); ap.add_argument("--max-model-len", type=int, default=16384)


def gpu_info():
    import subprocess
    return subprocess.run("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader", shell=True, capture_output=True, text=True).stdout.strip()
