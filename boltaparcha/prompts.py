"""Every sentence we say to the model, in one place.

Patram takes instructions about what to read, in which form, and what to leave out. The converter lives on that:
one prompt reads the questions and nothing else, one takes only the numbers out of a Hindi page, one looks at a
single question close up, one describes a drawing without helping with the answer.
"""

PLAIN = "Extract all text from this page."                          # the prompt of the model's own examples

PLAIN_ENGLISH = "Extract all English text from this page. Leave out the Hindi text, but keep the number of every question and the letter of every part."      # where both languages stand on every page

_FORM = """Write each question in this form, beginning with its printed number:
<number>. text of the question
(a) first option
(b) second option
(c) third option
(d) fourth option
"""

_RULES = """Rules:
- Copy every word, number and sign exactly as printed, even if it looks wrong. Do not solve or correct anything.
- Some questions have no options: write them without options.
- Write formulas, fractions, powers, indices, roots, Greek letters and chemical formulas in LaTeX between $ signs.
- Start a new line for each numbered statement and each list item, not at every printed line end.
- Write a table or a pair of lists as a Markdown table.
- Directions, passages and data that belong to several questions stand before the first of these questions.
- When parts of a sentence carry the letters P, Q, R, S, write the letter in front of its part: [P] first part [Q] next part.
- Write ____ for a printed gap, with its number if it has one: ___(21)___. Write [figure] where a drawing stands.
- Write [unclear] for a character or word you cannot read. Do not guess."""

TEXT_PAGE = ("This is a page of a printed exam paper with multiple choice questions. If it has two columns, read the left column first, "
             "then the right column. Read the questions. Leave out the page number, the booklet code at the bottom, stains and handwriting.\n\n" + _FORM + "\n" + _RULES)

TEXT_COLUMN = ("This is one column of a page of a printed exam paper with multiple choice questions. Read the questions from top to bottom. "
               "Leave out the page number, the booklet code at the bottom, stains and handwriting.\n\n" + _FORM + "\n" + _RULES)

BOTH = ("\n- Every question is printed in Hindi and in English. Read only the English and leave out the Hindi. Numbers, formulas and options that are printed only once belong to the English question.")

FIRST = "\n- Leave out the general instructions to the candidates. Begin with the first question."

CLOSE = ("This is one question cut out of a printed exam paper and enlarged. Read it exactly as printed.\n\n" + _FORM + "\n" + _RULES)

CLOSE_PART = ("This is an enlarged part of one column of a printed exam paper. Read the questions that can be seen in full, exactly as printed. "
              "Leave out questions that are cut off at the top or at the bottom edge.\n\n" + _FORM + "\n" + _RULES)

CLOSE_AGAIN = ("Look closely at this enlarged piece of a printed exam paper and copy it character by character: every word, digit, decimal point, minus sign, "
               "power, index and option. Keep misprints. Formulas in LaTeX between $ signs. Write [unclear] for anything you cannot read.")

ABOVE = ("This is a piece of a printed exam paper, cut out and enlarged. It holds directions, a passage, a table or data that belong to a question printed elsewhere, "
         "or the last lines of a question. Copy everything exactly as printed, from top to bottom.\n\n" + _RULES + "\n- Do not write a question or a heading of your own.")

NUMBERS = ("This page of an exam paper is printed in Hindi. Do not write any Hindi. For every question give only what does not depend on the language: "
           "the numbers, the formulas and the words printed in English letters, in the order in which they are printed.\n"
           "Answer with one line for each question, in this form:\n"
           "<number> | numbers and formulas of the question | a: ... | b: ... | c: ... | d: ...\n"
           "Write formulas in LaTeX between $ signs. Leave a place empty when there is nothing but Hindi words. Do not solve anything.")

NUMBERS_ONE = ("This is one question of an exam paper printed in Hindi, cut out and enlarged. Do not write any Hindi. Copy only what does not depend on the language: "
               "every number, every formula and every word printed in English letters, in the order in which they are printed, digit by digit.\n"
               "Answer with one line in this form:\n"
               "<number> | numbers and formulas of the question | a: ... | b: ... | c: ... | d: ...\n"
               "Write formulas in LaTeX between $ signs. Leave a place empty when there is nothing but Hindi words. Do not solve anything.")

FIGURE = ("Describe the drawing on this piece of an exam paper for a person who cannot see it. Say what kind of drawing it is, name every label and number in it, "
          "and say how the parts are placed or connected. Two to five short sentences. Do not solve the question, do not say which option is right, "
          "and do not mention anything that has to be worked out.")

FIGURES = ("This piece of an exam paper has more than one drawing. Describe every drawing for a person who cannot see it. Say to which part of the question it belongs and what kind of drawing it is, "
           "name every label and number in it, and say how the parts are placed or connected. Two to four short sentences for each drawing. Do not solve the question, "
           "and do not mention anything that has to be worked out.")

ANSWERS = ("This page is an official answer key. Give the answers as lines of the form\n1 a\n2 c\nwith the question number and the letter of the right option. "
           "Write [unclear] when a letter cannot be read.")
