# Reproduce the measurements

Use Python 3.11 or newer for replay. Run commands from the repository root. The bundled transcripts, keys and answer records let you score the experiments without downloading papers, model weights or a browser.

```sh
python -m pip install -r requirements.txt
python evaluate.py --require-complete --json report.json
python tests/all.py
```

`evaluate.py` replays raw Patram responses through the conversion pipeline, rebuilds the question objects and scores these and the saved baseline transcripts against a common key. It also replays the damaged model papers through the book assembler. The timing records, archive survey, first-look snapshot and official benchmark counts are stored inputs. Re-running the offline evaluator does not repeat GPU timing or execute the external benchmark. See [the scoring notes](../eval/AUDIT.md). A literal U+2014 from a source transcript is stored using a reversible Unicode escape. The loader restores it before scoring.

## Bring your own document

The [notebook](../notebooks/try_it.ipynb) is the short route. For a separate Linux GPU machine, start with approved access to [BharatGen Patram 1.5 7B](https://huggingface.co/bharatgenai/Patram1.5-7B). Use an isolated environment. The launcher uses the model's supplied serving script and patch files. Only run model code you trust. It can also use a local model directory.

```sh
python -m pip install -r requirements.txt vllm==0.30.0 huggingface_hub
python runs/serve.py --model bharatgenai/Patram1.5-7B --cards 2 --dtype float16 --max-model-len 12288
```

When the server reports ready, open a second terminal in the same environment. The server name defaults to `patram`. If memory is limited, retry with `--max-model-len 8192`.

```sh
python -m boltaparcha paper.pdf --server http://localhost:8000/v1 --title "Practice" --minutes 120 -o my-exam.html
python -m boltaparcha.web --server http://localhost:8000/v1
```

The web interface is intended for one operator at http://127.0.0.1:8080. The model receives images. The converter retains exam files and readings on disk. Use only permitted scans, keep the server private, and avoid private information. Review questions and warnings against the scan before distributing an exam. Use a new output name for a different model or a new run. The CLI checks scan bytes and the model name, but cannot tell if a different checkpoint now has the same name.

### One-card conversion

In a separate working environment, install `llmcompressor`. With a permitted copy of the weights in `/tmp/patram` run the following command.

```sh
python runs/smaller.py /tmp/patram /tmp/patram-4bit W4A16
```

In the serving environment use `python runs/serve.py --model /tmp/patram-4bit --cards 1 --max-model-len 8192`. The quantisation is weight-only, with 16-bit activations. The vision stack, adapters, embeddings, normalisation and output head are excluded. There is no fine-tuning. Full precision here means the 16-bit run. Each 4-bit replica uses one T4. Independent jobs can run on separate cards.

## Target pages with a server

The paper manifests in `eval/` carry source links, hashes and page numbers. Fetch in accordance with the source's conditions. No official scan is bundled. Downloading requires network access and PyMuPDF.

```sh
python -m pip install pymupdf
python eval/get_pages.py --out data/pages
python eval/get_pages.py --fresh --out data/pages
python eval/get_pages.py --others --out data/pages
python evaluate.py --live http://localhost:8000/v1 --steps plain,full --clean
python evaluate.py --live http://localhost:8000/v1 --steps plain,full --fresh
python evaluate.py --live http://localhost:8000/v1 --steps plain,full --others
```

Live `full` uses the current converter. To run the original frozen steps directly, use `runs/run_pipeline.py`. Write into a separate folder to preserve the released records. For example, with a running server use the following command.

```sh
python runs/run_pipeline.py --server http://localhost:8000/v1 --model patram --set fresh --pages data/pages --out data/new-run --only plain,full
```

A run resumes from existing readings. For a second independent trial, change the output folder. Live evaluation caches are in `eval/readings/live`. Start in a clean copy for a different server or checkpoint. GPU kernels and quantisation can change individual readings.

## Public benchmark

We used the official scorer on [olmOCR-bench](https://huggingface.co/datasets/allenai/olmOCR-bench), available under ODC-BY 1.0. The three selected subsets target mathematical notation, column order and tables. The 36, 231 and 188 pages have 458, 884 and 1,020 tests respectively. The test unit is a benchmark assertion. These figures do not measure exam usability or full question accuracy. No overall leaderboard score is claimed.

Use a Linux GPU environment with the Patram server running. `read_public.py` downloads the benchmark subsets. Use an absolute directory for the official scorer.

```sh
python runs/read_public.py --model patram --server http://localhost:8000/v1 --name patram --side 1800 --out /tmp/bench
sh runs/score_public.sh /tmp/bench
```

On a separate GPU session with free cards, use the comparator's document prompt and its 1,288-pixel input size. Copy the resulting `olmocr2` directory into the same benchmark folder to rescore both together.

```sh
python runs/read_public.py --model allenai/olmOCR-2-7B-1025 --name olmocr2 --prompt olmocr --side 1288 --out /tmp/bench
sh runs/score_public.sh /tmp/bench
```

Both models read one page at a time as input, without the exam pipeline. Their prompts and image sizes differ. Three multi-column and three table responses from Patram hit the length limit, as did two comparator table responses. They remain in the benchmark. The scoring script fetches the upstream [benchmark implementation](https://github.com/allenai/olmocr) and installs a separate environment with browser dependencies. Upstream data and scoring code can change. The saved [official counts](../eval/public.json) identify the denominators used here.

## Timing and cost

To repeat the timings with the two-card setup, download the practice input for the warm-up too. Use `--batch 4 --plans full` with the one-card server and its own weights directory for the quantised run.

```sh
python eval/get_pages.py --practice --out data/pages
python runs/speed.py --server http://localhost:8000/v1 --pages data/pages --name "Bolta Parcha" --machine "2 x Tesla T4" --weights /tmp/patram --out data/timing.json
```

Use the timings in [speed.json](../eval/speed.json) with the pricing assumptions recorded there. The 20-page batch used up to eight simultaneous requests on the two-card server and four on the smaller server. Input pages are the unit, including the cost of re-reading patches. The single-page latency is the median of five pages run in sequence on a warm server. The separate nine-page practice scan includes the cover and facing Hindi pages. Work per page varies considerably.

- Pages/minute = 60 × pages ÷ elapsed seconds.
- USD per thousand = hourly rental × 1,000 × elapsed seconds ÷ (3,600 × pages).
- Sample INR = hourly rental × sample seconds ÷ 3,600 × assumed INR per USD.

The two-card estimate assumes a shared four-card host at half the instance rate. An unshared host costs more. These estimates exclude cold start, human review, storage and transfer. They are rental equivalents, not payments or prices charged to students.
