# What the accuracy score missed

A student has to reach a question by its number, hear the options in the right order and decide when to ask for help. Finding the words somewhere on the page only covers part of that task.

## Three stages

1. **First look.** Prompts were developed on 16 practice pages. The layout detector also saw the 80 evaluation pages. After inspecting the errors on those 80 pages, we repaired the reader and revised the scorer for all systems. The initial snapshot is in [first_look.json](first_look.json) and the earlier code is in the [first comparison snapshot](https://github.com/Automationbot24x7/bolta-parcha/tree/3fabaef632418f5fba61e87b50f9e0bf01e41a1c). Some printed formats have several acceptable orders, including answer grids, lists and options inside a passage.
2. **Frozen comparison.** The key for the next 44 pages was prepared from scans before inspecting the systems' answers. Both sets use one target page per paper. `patram_full` replays the converter with the later repairs below disabled. Use this row to compare with other readers. The 4-bit run uses the same frozen logic. Models, prompts and preprocessing differ between systems.
3. **After audit.** We inspected the mismatches against enlarged scans and added checks. `patram_review` is the version in the product. It reuses the 16-bit model readings. It needs another independent test. The original failures remain in the frozen results.

## What counts

- **Right** means normalised tokens in order within a page. We compare each question or separately labelled part including its options. A passage or heading counts with the first item that introduces it. A repeating decimal, an omitted condition or an incorrect symbol can change the grade. The scorer accepts alternate printed layouts and ignores some punctuation, formatting and extra text. A right item is not guaranteed to be verbatim or complete as a navigable exam.
- **Slip** covers minor differences such as a long word off by a letter or two or a misplaced list marker. Slips count against accuracy. **Wrong** is a larger mismatch. A **silent error** is a wrong item without a question warning. This is a transcription proxy. It cannot say whether an error would change the student's answer. Baseline readers have no question warning channel in this comparison.
- **Warned** counts items inside a flagged question. This may include several parts or a correct transcription. A missing question has no associated warning. Warning precision, extra output and false alarms matter alongside the silent count. The official page test excludes drawing descriptions. Marks are a separate test of proximity to the text they belong to.
- **Right and placed**, added after inspection, also requires a unique match to the printed number, its body under that number and each scored text choice under the correct letter. A continuation without a number uses the page's continuation slot. Parts share the parent number. Shared text is still tested at page level. The extra-number column counts unexpected and repeated positive question numbers. It does not check all reading order, the final joined book or navigation by a user.
- **Uncertainty** uses 2,000 bootstrap draws of entire papers, with replacement, seed 7. Both systems have the same draw for paired differences. Intervals do not account for key error, model randomness or study design. Synthetic photos reuse the earlier pages and do not add papers.

## Findings on the new pages

The following are checks against the original print. Page IDs link the manifests, key and stored readings. The original scans stay at the source.

| Page | Frozen failure | Response and residual risk |
| --- | --- | --- |
| Y05 | A set symbol changed. | Both views can agree on the wrong glyph. |
| Y08 | The Part B heading disappeared. | The item counts as wrong even though the body is present. |
| Y09 | Both readings got a sequence of repeated letters wrong, differently. | Retain the disagreement after voting. A warning does not restore the sequence. |
| Y14 | A directions strip produced a stream of invented questions. The page held three real questions. The output included 99 extra numbers, all warned. The text score missed most of the damage. | Use the whole-page reading with a warning only if the count agrees with the margin and each stem is supported by the numbered crops. The stress test also simulates two invented readings with a plausible count. |
| Y20 | A decimal point became a ratio sign. | Flag this conflict even if two views outvote the third. |
| Y21 | The system silently repaired a spelling printed in the paper. | The original spelling remains the reference. The score penalises the change. |
| X08 | Part of a condition following a manufacturing table was dropped. | Flag the suspected gap even if both readings contain a table. |
| X09 | A section heading disappeared. | The error remains unflagged. |
| X18 | A table was incomplete. A booklet code became a question. | Keep the table warning. Suppress an unnumbered trailing code only when unsupported by the other reading and without choices. |

On mostly written pages the revised checks also compare marks at question endings. They recover seven placements in this set. An increased warning count is the price of some of the repairs. Seeing the same mistake twice remains a risk.

## Inspect it

```sh
python evaluate.py --fresh --errors patram_full
python evaluate.py --fresh --errors patram_review
python evaluate.py --others --errors patram_review
python tests/test_invented.py
python tests/test_review.py
```

After replay, compare `outputs/patram_full/Y14-p002.json` and `outputs/patram_review/Y14-p002.json` inside `eval/`. For a stricter whole-exam check, `python eval/copies.py --errors` compares the questions under their own numbers in six damaged versions of our original model paper. These are controlled experiments, separate from the archive study.

The labels came from AI-assisted transcription of enlarged pages with structural checks. A second transcription of a subset of the earlier set is in `key_second/`. There is no independent human adjudication. Reviewers can fetch the cited scans and inspect the key. No blind person has tested the product yet.
