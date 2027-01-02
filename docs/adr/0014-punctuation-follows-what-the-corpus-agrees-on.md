# 14. Punctuation follows what the corpus agrees on, and line breaks are the caller's choice

Status: accepted

## Context

Transcriptions carry the punctuation of their source: the head mark of each folio, the
shads that fill a pecha line (༑), and lines that end where the paper did. Modern editions
have rules of their own. botok has a function for this (`normalize_punctuation`), and there
are descriptions of the rules, but they do not agree on every point.

## Decision

An optional pass, `punctuation`, runs last. Where the sources disagree, BoCorpus (1,039
texts, 603 million characters) decides, and where it is divided the text is left alone.

| | In BoCorpus | Decision |
|---|---|---|
| tsheg between ང and a shad | with 2,173,000, without 9,200 | added |
| tsheg between another letter and a shad | with 7,900, without 10.2 million | removed |
| two shads | `། །` 4,983,000, `།།` 38,000 | `། །` |
| bare ག, two shads | `ག །` 265,000, `ག། །` 900 | `ག །` |
| bare ག, one shad | `ག` 19,200, `ག།` 4,600 | `ག` |
| bare ཀ | `ཀ །` 4,500, `ཀ། །` 400 | as ག |
| ག with ི ེ ོ | the shad is written in 70% | left alone, or as ག with `ga_with_vowels` |
| ཤ | divided | left alone |
| ང before ༔ | `ང༔` 95,000, `ང་༔` 10,500; the other way round in one modern edition | left alone |
| space after one shad | 95% | added |
| ༄༅ after a tsheg | 46,600 of 73,800 | removed: in 30 samples of 30 it was the head mark of a folio, often inside a word |

**In verse, ག takes ` །` where the lines around it end with `། །`** (`PUN-VERSE-GA`). Such a
line, with two or more neighbours of its length that end so, has ` །` in 98% of 109,000
cases. This is the mark that is most often forgotten, since
the shad seems to be there already. The rule repeats until nothing changes: where several
lines in a row end with ག, each waits for the one beside it. In the prayer book below this
finds 15 lines more than the 355 of the first time. The 98% was measured without it.

The same test for the other letters (`PUN-VERSE-SHAD`) is only a suggestion. Prose that
lists things also has clauses of one length.

**In prose, one shad ends a sentence inside a text** (`PUN-SENTENCE-SHAD`), and two stay at
the end of a title, a chapter or a text. This is the convention we chose, not what every
edition does: the prayer book below mostly keeps two after སོ, ངོ or འོ. So the rule has an id
of its own and can be switched off. Two shads in the middle of a sentence are only reported
(`PUN-PROSE-SHAD`): there they are often a verse too short or too uneven to be recognised.

**What is the author's or the editor's choice is not touched**: ༔,
༈, `།། །།` at the end of a section, and the ༄༅ that opens a text.

**Line breaks are changed only on request** (`layout`):

- `continuous` joins the lines, as on a pecha;
- `modern` joins them, then gives each line of verse, each text and each section its own line.
  Four clauses of one length in a row are verse. Prose stays one paragraph: nothing in the
  text says where its paragraphs are.

Each break is a change in the log like any other.

## What it does

- On all of BoCorpus, no letter changes. It takes about 2 seconds for a million characters.
- BoCorpus has no line breaks to compare with. In a modern prayer book of 5,644 lines, all
  joined and then laid out again, 3,463 of the 3,558 lines of verse were found again (97%).

## Differences with botok

- botok removes every ༄༅ after the first, and every ༈. In a collection of texts these say
  where each one starts.
- It makes `།། །།` into `། །`.
- It drops the shad after ག with a vowel sign (here an option), and after ཤ.
- It does not see that a line of verse lacks its ` །`.
- It can join lines, but not make them.

## Consequences

- `modern` loses the paragraphs of a text that has them. Keep the lines of a text that is
  already laid out.
- A head mark after a shad cannot be told from the start of a text. It stays, and `modern`
  starts a new line there.
- Short refrains and verses of fewer than four lines may stay in the paragraph around them.

## Left out

- **The non-breaking space inside `། །`**, which belongs to the page layout.
