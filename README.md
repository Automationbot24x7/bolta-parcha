# Bolta Parcha · बोलता पर्चा

**Take a practice exam by ear.** Give a library a scanned exam paper. Get back one offline HTML file with spoken maths, numbered questions, answer controls and a way to return to uncertain readings.

Built on [BharatGen Patram 1.5 7B](https://huggingface.co/bharatgenai/Patram1.5-7B) for Patram Innovision, Track 4, Built for Bharat. This is an independent practice tool with no connection to any examination body.

[Hear the difference](https://automationbot24x7.github.io/bolta-parcha/) · [Watch the film (2:56)](https://automationbot24x7.github.io/bolta-parcha/film.html) · [Take the exam](https://automationbot24x7.github.io/bolta-parcha/sample.html) · [Write an answer](https://automationbot24x7.github.io/bolta-parcha/written.html) · [Two-page report](WRITEUP.pdf) · [Notebook](notebooks/try_it.ipynb) · [Film transcript](docs/film-transcript.md)

## When the model solves the question

On a faint copy of our chemistry question, the model turned **x** into **5**. It had balanced the equation. A student would have heard the answer before getting a chance to solve it.

> C₃H₈ + x O₂ → 3 CO₂ + 4 H₂O

The Hindi page still had **x**. [Open the warning](https://automationbot24x7.github.io/bolta-parcha/check.html) to hear the conflict. Compare the [printed model question](docs/question6.jpg) with question 6 of the [clearer paper](https://automationbot24x7.github.io/bolta-parcha/sample.html). Both examples use our own exam, including the deliberately damaged copy.

We counted **2,122 distinct PDF links** on the two official pages of the Union Public Service Commission's archive. Of 60 drawn at random, 59 opened. **58 had no text layer.** None of the opened PDFs was tagged. The [draw and inspection records](study/) are included. These are links, and several links can refer to the same exam.

Popular exams already have typed practice sets. On 24 December we compared the categories listed by one practice site, Examsnet, with the archive titles. We estimate 1,788 of 2,122 links (84%) fell outside those categories. This is a title-based estimate of one site's coverage. It says nothing about copies elsewhere. See [the selection rules](eval/pick_others.py).

A library or school with permission to use a scan can convert it once, check the flagged items against the original and share the same file with a whole class. A student needs only a browser and a screen reader or an installed English voice. No GPU, account or network connection is needed to take the exam.

## Try it in a minute

Open [the demo](https://automationbot24x7.github.io/bolta-parcha/) or open `docs/index.html` locally. The exam files are self-contained. The two short audio examples on the landing page are recordings. The player itself uses the device's voice or your own screen reader.

1. Start the multiple-choice paper. With a screen reader, use the headings and radio buttons. In **Read it to me** mode, press **Q**, then **6**, then **Enter**. **F** explores a formula, **S** repeats shared text and **W** jumps to the next warning.
2. Press **A** through **D** to answer, **M** to mark for later and **End** to review. The model paper includes a practice answer key. Extra time is optional. Check the rules for your own exam.
3. Open [Water and the environment](https://automationbot24x7.github.io/bolta-parcha/written.html). In voice mode press **Enter** to write and **Escape** to return. Finish to export the answers for review. Written responses are not automatically graded.

Answers are stored locally where the browser permits it. Saving may be unavailable for a downloaded file or in private browsing. Export your answers before closing a session on a shared computer. Clear your attempt when finished.

### Convert a scan

Use Python 3.11 or newer. These commands replay the original Patram responses to the included scans. No weights are downloaded.

```sh
python -m pip install -r requirements.txt
python -m boltaparcha.web --demo
```

Open http://127.0.0.1:8080, choose a sample, then **Make the practice exam**. The command-line equivalent for the longer paper is below. Keep the output name so the CLI can find its readings.

```sh
python -m boltaparcha sample/model-paper-scan.pdf --title "Model paper: General Ability and Mathematics" --minutes 30 -o sample/model-paper-exam.html
```

**For a new document**, use the [GPU notebook](notebooks/try_it.ipynb) with approved model access, or follow the [serving guide](runs/REPRODUCE.md). Use numbered English questions in a permitted PDF, image or folder of photos. The model server receives the page images.

```sh
python -m boltaparcha paper.pdf --server http://localhost:8000/v1 --title "Practice" -o exam.html
```

## Evidence

**84 distinct target papers, 124 sampled pages, 715 scored questions or parts.** Simulated photos reuse earlier pages. The ten practice papers are separate. The most useful comparison is the first run on 44 new papers, with the converter frozen and the key prepared before inspecting the systems' answers.

| Reader | Mostly written, matches / 131 | Silent | Warned | New MCQ, matches / 133 | Silent | Warned |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR | 78 (59.5%) | 52 | 0 | 16 (12.0%) | 113 | 0 |
| Chrome | 73 (55.7%) | 57 | 0 | 53 (39.8%) | 75 | 0 |
| olmOCR 2 | 121 (92.4%) | 9 | 0 | 125 (94.0%) | 8 | 0 |
| Patram once, 16-bit | 120 (91.6%) | 10 | 0 | 127 (95.5%) | 5 | 0 |
| **Bolta Parcha, 16-bit** | 126 (96.2%) | 2 | 19 | 126 (94.7%) | 5 | 1 |
| Bolta Parcha, 4-bit | 122 (93.1%) | 2 | 27 | 126 (94.7%) | 4 | 6 |

A **match** means the normalised transcription agrees with the AI-assisted reference on the page. A **silent error** is a substantive mismatch with no warning. Minor slips count against accuracy and are reported separately. Warnings count affected items, including correct ones. Most baseline readers return only text, so all their substantive errors count as silent. The comparison measures transcription and whether an error was flagged. It cannot establish that someone could finish the exam independently.

- **Mostly written.** This set contains 117 written items and 14 multiple-choice questions. The frozen 16-bit system reduced silent errors from 10 to 2 compared with one pass. The paired change was -6.1 [-16.0, -0.7] percentage points with a 95% paper-level bootstrap interval. The 19 flagged items contained 1 substantive mismatch. In total, 126 matched the reference, two had small slips and three had substantive errors. It placed 81 of 97 marks correctly, down from 89. The written-only and marks results are in [the full tables](eval/RESULTS.md).
- **New multiple choice.** Both systems missed 5 errors without warning. A single pass matched one more question. The frozen version had 126 matches, one slip and six substantive errors. One strip of instructions generated 99 extra numbers. Most of that damage was invisible to a page-text score. We now also test whether each body and its options can be found under the correct number and letter.
- **After audit.** A new fallback compares the printed layout, complete question stems and the whole page. We also preserve conflicting symbols and look for text lost after a table. The current product leaves 1 and 3 silent errors respectively, warns on 27 and 6 items, and places 88/97 marks correctly. Those are repairs on inspected examples. They need fresh testing.
- **Earlier set.** The initial converter matched 94.7% of 451 items before inspection. The one-pass figure in the table uses the current scoring rules. We inspected the errors and revised both the converter and the rules for accepted layouts. The film shows the later 441/451 result with 1 silent error. On these same pages olmOCR 2 matched 444 items. See the [error audit and history](eval/AUDIT.md).

### How to reproduce the numbers

```sh
python evaluate.py --require-complete --json report.json
```

The script rebuilds the outputs from stored readings, scores every system against the same key, runs the damaged-copy experiment and prints the tables. It calculates costs from recorded timings and percentages from saved official benchmark counts. No model download is needed. [Re-run the GPU experiments](runs/REPRODUCE.md) · [Inspect every table](eval/RESULTS.md) · [Check a failure](eval/AUDIT.md)

### Public benchmark

We chose three subsets of olmOCR-bench for maths, reading order and tables. The official scorer ran 2,362 tests on 455 pages before any exam checks. We used the document prompt and image size for each model. Patram led on tables and trailed on the other two subsets. We use it for the exam because we can ask separately for Hindi numbers, individual regions and the structure of an answer. The benchmark does not score these checks.

| Reader | Old maths scans / 458 | Multiple columns / 884 | Tables / 1,020 |
| --- | ---: | ---: | ---: |
| olmOCR 2 7B | 78.8% | 84.3% | 81.5% |
| Patram 1.5 7B | 74.9% | 76.8% | 83.6% |

### Throughput and quantisation

| Reader | GPU | Weights | Pages/min | One page | USD/1,000 pages |
| --- | ---: | ---: | ---: | ---: | ---: |
| Patram once | 2 x Tesla T4 | 15.5 GB | 2.8 | 42 s | 12.71 |
| 16-bit | 2 x Tesla T4 | 15.5 GB | 0.6 | 117 s | 57.54 |
| 4-bit | 1 x Tesla T4 | 5.9 GB | 0.3 | 166 s | 28.29 |

The warm timing run covered 20 target pages. The isolated latency is the median of five pages run sequentially. Mumbai rental equivalents use $0.579/hour for a single T4 and $2.153/hour for half of a four-T4 host. Each T4 had 16 GB. Weight sizes exclude runtime memory.

The 4-bit setup fits one card. On mostly written pages it matched 122 items against 126 for the 16-bit version, with two silent errors each. On the new multiple-choice pages both matched 126 items. The 4-bit version missed four silently compared with five at 16 bits. The [paired estimates](eval/RESULTS.md) show how uncertain those differences are.

Our separate nine-page sample took 895.7 seconds on one warm T4 with 4-bit weights. That works out to **USD 0.144**. The film uses an illustrative exchange rate of 90 INR per USD. The cover and facing language pages make this a different workload from the batch of 20 target pages. Human checking, startup, transfer and storage are extra. The same file can be reused without rerunning Patram. [Timing records](eval/speed.json) · [Sample timing](eval/sample-time.json)

## Inside the converter

1. [Find the layout](boltaparcha/locate.py) from the print. Separate columns and identify candidate question starts. Use the model's whole-page reading alongside instructions tailored to the column. The [prompts](boltaparcha/prompts.py) ask it to preserve formulas and options.
2. [Check the readings](boltaparcha/convert.py) against one another, against numbers on the corresponding Hindi page where available, and against how much print is visible. If text appears to be missing, ask Patram about an enlarged region. Compare answers field by field. Retain high-risk disagreements even after a vote.
3. [Make the exam](boltaparcha/player.py) with headings, choices, writing fields, navigable formulas and warnings. The finished HTML contains the questions, controls, font and reader. It requires no model server.

## Limits and next test

No blind person has tested it yet. [NVDA speech log](docs/nvda-log.md) and automated browser checks cover some keyboard paths and labels. The next study should measure whether blind candidates can find a shared passage, detect a disputed symbol, answer a timed section and resume without help. It should also measure how often warnings interrupt a correct question.

- The key was made with AI-assisted transcription of enlarged pages. It is not independently human-certified. The scorer searches for normalised words and symbols in order on a page. Extra text can escape that check. See [scoring details](eval/AUDIT.md).
- Every reading can make the same mistake. Drawings have unverified machine descriptions and are excluded from the text score. A resistor value on our damaged sample changed from 4 Ω to 1 Ω.
- English is the output language. Hindi helps cross-check numbers. Hindi-only scans, handwriting, nested question numbering and unusual layouts can fail. Reject or review unreadable scans before sharing.
- This is for practice only. Review the source before relying on any disputed reading.

## Credits and use

Original code is licensed under [Apache 2.0](LICENSE). The project uses BharatGen Patram 1.5 7B, vLLM, NumPy, Pillow, pypdfium2 and [Atkinson Hyperlegible Next](player/fonts/OFL.txt). Made with the help of AI tools. Model access and third-party materials retain their own terms.

The evaluation uses question-level transcriptions and outputs derived from public [UPSC question papers](https://upsc.gov.in/examinations/previous-question-papers). Source links and hashes appear in the manifests under `eval/`. No official paper or page image is included. The example papers were written for this project.
