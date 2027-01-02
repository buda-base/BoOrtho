# 13. A model that reads the whole passage suggests what does not belong

Status: accepted

## Context

The passes look for one kind of mistake each: a near letter, a homophone, a verb in the
wrong tense. They read at most a few syllables around it. Many of the mistakes that
reviewers correct are none of these, or can only be seen from further away.

## Decision

An optional pass, `context`, asks a model that reads 512 syllables at once, on both sides
([BDRC/Bo-Syllable-BERT](https://huggingface.co/BDRC/Bo-Syllable-BERT), trained on
BoCorpus). One syllable is one token. For each, the model compares what is written with up
to 24 spellings it can be confused with: near letters, other forms of the same verb, other
case particles. It is suggested when it fits better by more than 1.5 (log10).

- **It only suggests**, whatever the margin.
- **It reads the syllable it judges.** It was trained on texts where some syllables had
  been replaced by one they can be confused with, so what is written counts, but is not
  trusted.
- **A syllable it does not know is left alone**, and so is Sanskrit and what is near it.
- **It runs after the homophone pass and before the grammar pass**, and is off by default.
- **The model is an 8-bit ONNX file**, pinned to a revision, and runs on a CPU: about 12
  seconds for 120,000 syllables on 16 threads.
- **The model is private for now.** Without access to it the pass says so and stops.
  Anything with a `judge` method can take its place (`context_model`).

## What it does

On the transcriptions of `BDRC/tibetan-spelling-correction-dataset`, whose lines were joined
again in order (validation and test, 109,749 syllables):

| margin | suggestions | what the reviewer wrote | where he changed nothing |
|---|---|---|---|
| 1 | 2,227 | 870 (39%) | 1,032 |
| **1.5** | 1,534 | 704 (46%) | 645 |
| 2 | 1,075 | 550 (51%) | 407 |

At a margin of 1, 591 of the 870 are found by neither the look-alike pass (657 suggestions,
364 right) nor the homophone pass (1,282 suggestions, 179 right). Those two find 217 that it
does not, so it does not replace them.

Some of the last column are mistakes the reviewer left, but nobody has counted them.

## Consequences

- **It needs whole texts.** Given the same lines one by one, at a margin of 1 it suggests
  1,077 changes, of which 227 are right.
- It prefers what the corpus writes most, also where a house style or a rare word differs.
- `scripts/evaluate_context.py` gives the figures above. Tests use a fake model.

## Left out

- **The model at full precision.** It is four times larger and 2.6 times slower. Of its 800
  surest changes 451 are right, against 447 for the 8-bit one. The margins of the two differ
  by 0.29 on average, so they do not agree on every suggestion near the threshold.
- **Applying the surest changes.** Even above a margin of 2, only half are right.
