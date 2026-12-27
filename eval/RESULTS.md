# Evaluation tables

Run `python evaluate.py --require-complete --readme` from the repository root to regenerate the tables. The [error audit](AUDIT.md) defines every measure and explains which rows come from work after looking at the errors. Counts include items that were skipped or read only in part. A question with multiple separately labelled written parts can contribute several items.

## Every set and reader

The **frozen** row is the primary comparison on the two new sets. “Revisited” is the first 80 pages after repairs. “After audit” is the product after the second round of inspection. “Wrong & warned” is the intersection, so it can be much smaller than “Warned”. The last column counts pages where every scored item is right.

<!-- table: counts -->
| Set | Reader | Items | Right | Right % | Slips | Silent | Warned | Wrong & warned | Marks | All items right, pages |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Revisited | Chrome | 451 | 159 | 35.3 | 12 | 280 | 0 | 0 | - | 3/80 |
| Revisited | Windows | 451 | 105 | 23.3 | 7 | 339 | 0 | 0 | - | 0/80 |
| Revisited | olmOCR 2 | 451 | 444 | 98.4 | 1 | 6 | 0 | 0 | - | 73/80 |
| Revisited | Patram once | 451 | 436 | 96.7 | 7 | 8 | 0 | 0 | - | 66/80 |
| Revisited | Bolta Parcha, frozen | 451 | 441 | 97.8 | 5 | 1 | 13 | 4 | - | 70/80 |
| Revisited | After audit | 451 | 441 | 97.8 | 5 | 1 | 14 | 4 | - | 70/80 |
| Revisited | 4-bit, frozen | 451 | 437 | 96.9 | 7 | 3 | 22 | 4 | - | 67/80 |
| Simulated photos | Chrome | 451 | 146 | 32.4 | 17 | 288 | 0 | 0 | - | 3/80 |
| Simulated photos | Windows | 451 | 71 | 15.7 | 6 | 374 | 0 | 0 | - | 0/80 |
| Simulated photos | olmOCR 2 | 451 | 440 | 97.6 | 3 | 8 | 0 | 0 | - | 71/80 |
| Simulated photos | Patram once | 451 | 431 | 95.6 | 7 | 13 | 0 | 0 | - | 61/80 |
| Simulated photos | Bolta Parcha, frozen | 451 | 436 | 96.7 | 6 | 2 | 24 | 7 | - | 66/80 |
| Simulated photos | After audit | 451 | 436 | 96.7 | 6 | 2 | 25 | 7 | - | 66/80 |
| Simulated photos | 4-bit, frozen | 451 | 429 | 95.1 | 5 | 1 | 43 | 16 | - | 63/80 |
| New MCQ | Chrome | 133 | 53 | 39.8 | 5 | 75 | 0 | 0 | - | 1/24 |
| New MCQ | Windows | 133 | 16 | 12.0 | 4 | 113 | 0 | 0 | - | 0/24 |
| New MCQ | olmOCR 2 | 133 | 125 | 94.0 | 0 | 8 | 0 | 0 | - | 20/24 |
| New MCQ | Patram once | 133 | 127 | 95.5 | 1 | 5 | 0 | 0 | - | 19/24 |
| New MCQ | Bolta Parcha, frozen | 133 | 126 | 94.7 | 1 | 5 | 1 | 1 | - | 17/24 |
| New MCQ | After audit | 133 | 127 | 95.5 | 1 | 3 | 6 | 2 | - | 18/24 |
| New MCQ | 4-bit, frozen | 133 | 126 | 94.7 | 1 | 4 | 6 | 2 | - | 17/24 |
| Mostly written | Chrome | 131 | 73 | 55.7 | 1 | 57 | 0 | 0 | 61/97 | 1/20 |
| Mostly written | Windows | 131 | 78 | 59.5 | 1 | 52 | 0 | 0 | 20/97 | 1/20 |
| Mostly written | olmOCR 2 | 131 | 121 | 92.4 | 1 | 9 | 0 | 0 | 56/97 | 11/20 |
| Mostly written | Patram once | 131 | 120 | 91.6 | 1 | 10 | 0 | 0 | 89/97 | 13/20 |
| Mostly written | Bolta Parcha, frozen | 131 | 126 | 96.2 | 2 | 2 | 19 | 1 | 81/97 | 15/20 |
| Mostly written | After audit | 131 | 126 | 96.2 | 2 | 1 | 27 | 2 | 88/97 | 15/20 |
| Mostly written | 4-bit, frozen | 131 | 122 | 93.1 | 1 | 2 | 27 | 6 | 79/97 | 15/20 |
<!-- end -->

## Isolate the written items

The mostly written set also contains 14 multiple-choice items. Those are excluded from this table.

<!-- table: written -->
| Written items only | Items | Right | Slips | Silent | Warned | Wrong and warned | Marks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Patram once | 117 | 107 | 1 | 9 | 0 | 0 | 89/97 |
| Bolta Parcha, frozen | 117 | 112 | 2 | 2 | 18 | 1 | 81/97 |
| After audit | 117 | 112 | 2 | 1 | 26 | 2 | 88/97 |
| 4-bit, frozen | 117 | 109 | 1 | 1 | 26 | 6 | 79/97 |
<!-- end -->

## Can the student reach the question?

Additional diagnostic on readers returning structured questions. “Right and placed” counts only items already right, with the text under its number and scored options under the correct letters. Extra numbers include duplicates. See [the Y14 failure](AUDIT.md).

<!-- table: navigation -->
| Set | Reader | Items | Unique number match | Right and placed | Options under correct letter | Extra numbers |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| New MCQ | Patram once | 133 | 133 | 127 | 528/532 | 0 |
| New MCQ | Bolta Parcha, frozen | 133 | 131 | 124 | 516/532 | 99 |
| New MCQ | After audit | 133 | 133 | 127 | 528/532 | 0 |
| New MCQ | 4-bit, frozen | 133 | 131 | 124 | 516/532 | 5 |
| Mostly written | Patram once | 131 | 123 | 113 | 56/56 | 1 |
| Mostly written | Bolta Parcha, frozen | 131 | 131 | 126 | 56/56 | 1 |
| Mostly written | After audit | 131 | 131 | 126 | 56/56 | 0 |
| Mostly written | 4-bit, frozen | 131 | 131 | 122 | 56/56 | 1 |
<!-- end -->

### Which items carry warnings?

These four mutually exclusive counts cover every scored item. A mismatch here includes slips, so the quiet mismatch count can exceed the silent-error count. The placement check additionally requires the body and options under their own labels. Extra question numbers are counted separately above. Plain transcripts have no placement test.

<!-- table: warnings -->
| Set | Reader | Test | Match, quiet | Match, warned | Mismatch, quiet | Mismatch, warned |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| New MCQ | Patram once | Page | 127 | 0 | 6 | 0 |
| New MCQ | Patram once | Placed | 127 | 0 | 6 | 0 |
| New MCQ | Bolta Parcha, frozen | Page | 126 | 0 | 6 | 1 |
| New MCQ | Bolta Parcha, frozen | Placed | 124 | 0 | 8 | 1 |
| New MCQ | 4-bit, frozen | Page | 122 | 4 | 5 | 2 |
| New MCQ | 4-bit, frozen | Placed | 120 | 4 | 7 | 2 |
| New MCQ | olmOCR 2 | Page | 125 | 0 | 8 | 0 |
| New MCQ | After audit | Page | 123 | 4 | 4 | 2 |
| New MCQ | After audit | Placed | 123 | 4 | 4 | 2 |
| Mostly written | Patram once | Page | 120 | 0 | 11 | 0 |
| Mostly written | Patram once | Placed | 113 | 0 | 18 | 0 |
| Mostly written | Bolta Parcha, frozen | Page | 108 | 18 | 4 | 1 |
| Mostly written | Bolta Parcha, frozen | Placed | 108 | 18 | 4 | 1 |
| Mostly written | 4-bit, frozen | Page | 101 | 21 | 3 | 6 |
| Mostly written | 4-bit, frozen | Placed | 101 | 21 | 3 | 6 |
| Mostly written | olmOCR 2 | Page | 121 | 0 | 10 | 0 |
| Mostly written | After audit | Page | 101 | 25 | 3 | 2 |
| Mostly written | After audit | Placed | 101 | 25 | 3 | 2 |
<!-- end -->

## Paired differences

Negative numbers in the silent column mean fewer undetected errors. Draws are paired at source-paper level. Intervals are descriptive, especially on the revisited pages.

<!-- table: paired -->
| Frozen minus one pass, percentage points | Right [95% interval] | Silent [95% interval] |
| --- | ---: | ---: |
| Revisited | +1.1 [+0.2, +2.2] | -1.6 [-2.7, -0.6] |
| Simulated photos | +1.1 [-0.4, +2.8] | -2.4 [-3.9, -1.1] |
| New MCQ | -0.8 [-3.6, +1.6] | +0.0 [-2.2, +2.3] |
| Mostly written | +4.6 [-1.3, +14.3] | -6.1 [-16.0, -0.7] |
<!-- end -->

Same frozen plan and target pages, with W4A16 on one T4 compared with 16-bit weights on two T4s.

<!-- table: quant -->
| 4-bit minus 16-bit, percentage points | Right [95% interval] | Silent [95% interval] |
| --- | ---: | ---: |
| Revisited | -0.9 [-2.0, +0.0] | +0.4 [+0.0, +1.1] |
| Simulated photos | -1.6 [-3.5, +0.2] | -0.2 [-0.7, +0.0] |
| New MCQ | +0.0 [-2.3, +2.1] | -0.8 [-2.3, +0.0] |
| Mostly written | -3.1 [-13.3, +2.7] | +0.0 [-2.1, +2.3] |
<!-- end -->

## Speed and rental estimates

Warm model. Rate estimates, [timing and machine details](speed.json) and [separate model-paper run](sample-time.json) are fixed inputs. The script computes throughput and rental costs. Memory in the table covers weights only.

<!-- table: speed -->
| reader | machine | GB of weights | pages per minute | seconds for one page alone | looks per page | US$ per 1,000 pages |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bolta Parcha, one plain look at each page | 2 x Tesla T4 | 15.5 | 2.8 | 42 | 1.0 | 12.71 |
| Bolta Parcha | 2 x Tesla T4 | 15.5 | 0.6 | 117 | 7.0 | 57.54 |
| Bolta Parcha, 4 bits | 1 x Tesla T4 | 5.9 | 0.3 | 166 | 7.5 | 28.29 |
<!-- end -->

## Public benchmark

Official olmOCR-bench tests, single page readings. See [saved counts](public.json) and [how to rerun the public benchmark](../runs/REPRODUCE.md). No exam-specific checks are applied here.

<!-- table: public -->
| system | old scans of maths (458) | several columns (884) | tables (1020) | who measured |
| --- | ---: | ---: | ---: | ---: |
| olmOCR 2 7B | 78.8 | 84.3 | 81.5 | Project run, official scorer |
| Patram 1.5 7B | 74.9 | 76.8 | 83.6 | Project run, official scorer |
<!-- end -->

## Accuracy and warning rates by reader, in percent

### Mostly written papers

<!-- table: others -->
| % of questions | read right | 95 % interval | right or a slip | wrong, student not told | 95 % interval | announced as not sure | marks in their place (97) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR, whole page (what NVDA offers) | 59.5 | 42 to 73 | 60.3 | 39.7 | 26 to 57 | 0.0 | 20.6 |
| Chrome 159 text extraction, as a screen reader gets it | 55.7 | 39 to 69 | 56.5 | 43.5 | 30 to 61 | 0.0 | 62.9 |
| olmOCR 2 7B, whole page | 92.4 | 88 to 96 | 93.1 | 6.9 | 3 to 12 | 0.0 | 57.7 |
| Patram, whole page, one plain sentence | 91.6 | 82 to 98 | 92.4 | 7.6 | 2 to 18 | 0.0 | 91.8 |
| Bolta Parcha, frozen vote | 96.2 | 93 to 99 | 97.7 | 1.5 | 0 to 4 | 14.5 | 83.5 |
| Bolta Parcha, after audit | 96.2 | 93 to 99 | 97.7 | 0.8 | 0 to 2 | 20.6 | 90.7 |
| Bolta Parcha, Patram in 4 bits | 93.1 | 83 to 99 | 93.9 | 1.5 | 0 to 4 | 20.6 | 81.4 |
<!-- end -->

### New multiple choice

<!-- table: fresh -->
| % of questions | read right | 95 % interval | right or a slip | wrong, student not told | 95 % interval | announced as not sure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR, whole page (what NVDA offers) | 12.0 | 4 to 22 | 15.0 | 85.0 | 74 to 94 | 0.0 |
| Chrome 159 text extraction, as a screen reader gets it | 39.8 | 28 to 53 | 43.6 | 56.4 | 42 to 70 | 0.0 |
| olmOCR 2 7B, whole page | 94.0 | 88 to 99 | 94.0 | 6.0 | 1 to 12 | 0.0 |
| Patram, whole page, one plain sentence | 95.5 | 92 to 99 | 96.2 | 3.8 | 1 to 7 | 0.0 |
| Bolta Parcha, frozen vote | 94.7 | 91 to 98 | 95.5 | 3.8 | 1 to 7 | 0.8 |
| Bolta Parcha, after audit | 95.5 | 92 to 98 | 96.2 | 2.3 | 0 to 5 | 4.5 |
| Bolta Parcha, Patram in 4 bits | 94.7 | 91 to 98 | 95.5 | 3.0 | 1 to 6 | 4.5 |
<!-- end -->

### Historical first look at the earlier set

These percentages were saved before the first repairs. See [the original record](first_look.json).

<!-- table: first -->
| First look, % | Right | Silent | Warned |
| --- | ---: | ---: | ---: |
| Windows | 23.3 | 75.2 | 0.0 |
| Chrome | 35.3 | 62.1 | 0.0 |
| olmOCR 2 | 98.2 | 1.6 | 0.0 |
| Patram once | 96.0 | 2.4 | 0.0 |
| Initial converter | 94.7 | 2.0 | 9.1 |
<!-- end -->

### Earlier pages after repairs, adding one step at a time

The intermediate rows show why the final close look and vote matter. Intermediate versions can warn more often while getting fewer questions right.

<!-- table: main -->
| % of questions | read right | 95 % interval | right or a slip | wrong, student not told | 95 % interval | announced as not sure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR, whole page (what NVDA offers) | 23.3 | 17 to 30 | 24.8 | 75.2 | 68 to 82 | 0.0 |
| Chrome 159 text extraction, as a screen reader gets it | 35.3 | 28 to 43 | 37.9 | 62.1 | 54 to 70 | 0.0 |
| Windows OCR, our column cut | 34.6 | 25 to 44 | 42.4 | 57.6 | 48 to 67 | 0.0 |
| Tesseract 5.3, whole page | 29.7 | 22 to 38 | 33.0 | 67.0 | 58 to 75 | 0.0 |
| olmOCR 2 7B, whole page | 98.4 | 97 to 100 | 98.7 | 1.3 | 0 to 3 | 0.0 |
| Patram, whole page, one plain sentence | 96.7 | 95 to 98 | 98.2 | 1.8 | 1 to 3 | 0.0 |
|   + column by column | 94.5 | 92 to 97 | 96.5 | 3.5 | 2 to 5 | 0.0 |
|   + told what to read, how, and what to leave out | 94.2 | 92 to 97 | 95.8 | 4.2 | 2 to 7 | 0.0 |
|   + numbers of the Hindi page as a witness | 94.2 | 92 to 97 | 95.8 | 1.8 | 1 to 3 | 4.4 |
|   + ink that nobody read | 94.2 | 92 to 97 | 95.8 | 1.8 | 1 to 3 | 4.7 |
|   + every page read a second time | 94.9 | 92 to 97 | 96.5 | 0.4 | 0 to 1 | 8.6 |
| Bolta Parcha, frozen vote | 97.8 | 96 to 99 | 98.9 | 0.2 | 0 to 1 | 2.9 |
| Bolta Parcha, after audit | 97.8 | 96 to 99 | 98.9 | 0.2 | 0 to 1 | 3.1 |
| Bolta Parcha, Patram in 4 bits | 96.9 | 95 to 98 | 98.4 | 0.7 | 0 to 2 | 4.9 |
<!-- end -->

### The same pages as simulated photos

<!-- table: main-photos -->
| % of questions | read right | 95 % interval | right or a slip | wrong, student not told | 95 % interval | announced as not sure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR, whole page (what NVDA offers) | 15.7 | 10 to 22 | 17.1 | 82.9 | 75 to 89 | 0.0 |
| Chrome 159 text extraction, as a screen reader gets it | 32.4 | 25 to 40 | 36.1 | 63.9 | 55 to 73 | 0.0 |
| Windows OCR, our column cut | 20.2 | 14 to 27 | 22.0 | 78.0 | 70 to 85 | 0.0 |
| olmOCR 2 7B, whole page | 97.6 | 96 to 99 | 98.2 | 1.8 | 0 to 3 | 0.0 |
| Patram, whole page, one plain sentence | 95.6 | 94 to 97 | 97.1 | 2.9 | 2 to 4 | 0.0 |
|   + column by column | 93.6 | 91 to 96 | 95.6 | 4.4 | 3 to 6 | 0.0 |
|   + told what to read, how, and what to leave out | 91.8 | 89 to 94 | 94.0 | 6.0 | 4 to 9 | 0.0 |
|   + numbers of the Hindi page as a witness | 91.8 | 89 to 94 | 94.0 | 3.3 | 2 to 5 | 7.1 |
|   + ink that nobody read | 91.8 | 89 to 94 | 94.0 | 2.9 | 2 to 4 | 9.1 |
|   + every page read a second time | 92.2 | 89 to 95 | 94.5 | 0.4 | 0 to 1 | 14.4 |
| Bolta Parcha, frozen vote | 96.7 | 95 to 98 | 98.0 | 0.4 | 0 to 1 | 5.3 |
| Bolta Parcha, after audit | 96.7 | 95 to 98 | 98.0 | 0.4 | 0 to 1 | 5.5 |
| Bolta Parcha, Patram in 4 bits | 95.1 | 93 to 97 | 96.2 | 0.2 | 0 to 1 | 9.5 |
<!-- end -->

## Whole-book stress test on our own model paper

The finished exam must reproduce the text under the correct question number. The key is generated from our source. A refusal is reported separately.

<!-- table: copies -->
| copy | height of a line, pixels | right | a slip | wrong, with a warning | not shown | wrong, student not told | questions nobody printed, without a warning |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| photocopy, 110 dpi | 15 | 23 | 0 | 0 | 0 | 1 | 0 |
| photocopy, 84 dpi | 12 | 19 | 0 | 5 | 0 | 0 | 0 |
| photocopy, 72 dpi | 10 to 11 | 7 | 0 | 17 | 0 | 0 | 0 |
| photocopy, 60 dpi | 8 to 9 | 2 | 0 | 10 | 12 | 0 | 0 |
| photocopy, 50 dpi | 7 to 8 | 0 | 0 | 0 | 24 | 0 | 0 |
| phone photo (made by a program) | 17 to 20 | 24 | 0 | 0 | 0 | 0 | 0 |
<!-- end -->

## Error categories on the two new sets

An item may have several types of errors. Category counts may overlap.

<!-- table: others-errors -->
| questions with this error | a number | a sign or symbol | a word | a 'not' or 'only' | missing words | extra words | scrambled or missing part |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR, whole page (what NVDA offers) | 36 | 12 | 16 | 0 | 9 | 5 | 12 |
| Chrome 159 text extraction, as a screen reader gets it | 18 | 19 | 32 | 1 | 30 | 1 | 27 |
| olmOCR 2 7B, whole page | 2 | 5 | 2 | 0 | 0 | 0 | 0 |
| Patram, whole page, one plain sentence | 7 | 1 | 2 | 0 | 0 | 1 | 1 |
| Bolta Parcha, frozen vote | 1 | 1 | 0 | 0 | 2 | 0 | 1 |
| Bolta Parcha, after audit | 1 | 1 | 0 | 0 | 2 | 0 | 1 |
| Bolta Parcha, Patram in 4 bits | 1 | 1 | 0 | 0 | 7 | 0 | 1 |
<!-- end -->

<!-- table: fresh-errors -->
| questions with this error | a number | a sign or symbol | a word | a 'not' or 'only' | missing words | extra words | scrambled or missing part |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR, whole page (what NVDA offers) | 54 | 26 | 37 | 4 | 50 | 8 | 37 |
| Chrome 159 text extraction, as a screen reader gets it | 29 | 21 | 17 | 3 | 37 | 4 | 15 |
| olmOCR 2 7B, whole page | 4 | 4 | 0 | 0 | 1 | 0 | 0 |
| Patram, whole page, one plain sentence | 1 | 2 | 1 | 0 | 0 | 0 | 0 |
| Bolta Parcha, frozen vote | 2 | 2 | 1 | 0 | 0 | 0 | 0 |
| Bolta Parcha, after audit | 1 | 2 | 1 | 0 | 0 | 0 | 0 |
| Bolta Parcha, Patram in 4 bits | 2 | 1 | 2 | 1 | 1 | 0 | 2 |
<!-- end -->
