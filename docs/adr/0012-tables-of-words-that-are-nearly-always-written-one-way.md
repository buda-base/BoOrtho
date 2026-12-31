# 12. Tables of words that are nearly always written one way

Date: 2026-12-31

## Decision

Two tables, each made beforehand from a corpus by a script, and used without a model.
Both only suggest, and neither runs by default.

**`misspelling`, a new pass.** Two syllables that are nearly always written with another
letter: བྱུང་ཆུབ for བྱང་ཆུབ, ཕུན་སམ for ཕུན་སུམ. A row needs a word of a word list that is 20 times more
common, one letter away, and found between the same words. Rows for Sanskrit are for one
syllable, where ང and ད, or ན and ཎ, were confused: ངྷརྨ for དྷརྨ, མདྒ for མངྒ, མནྜལ for མཎྜལ.

**Five rules in `grammar`**, about the form of a particle beside a given word:

| Rule | Example |
|---|---|
| GRA-ZHING | གསུངས་ཞིང → གསུངས་ཤིང |
| GRA-PA | གུས་བར → གུས་པར |
| GRA-CASE | ལྷ་རྣམས་ཀྱི་བསྐོར་བ → ལྷ་རྣམས་ཀྱིས་བསྐོར་བ |
| GRA-WISH | རྒྱས་པ་མཛོད → རྒྱས་པར་མཛོད |
| GRA-CES | རྒྱལ་ལོ། །ཅེས → རྒྱལ་ལོ། །ཞེས |

`scripts/build_misspellings.py` and `scripts/build_neighbours.py` make the tables from any
corpus. The published ones come from
[BoCorpus](https://huggingface.co/datasets/openpecha/BoCorpus) and botok's word lists.

## Why

- **ཞིང after a verb** is hard to judge by its last letter, because ཞིང is also a realm:
  སངས་རྒྱས་ཞིང is right. So the rule only knows verbs that have ཅིང or ཤིང at least 30 times more
  often, and none that often ends a noun.
- **པ or བ** depends on the word: after ང, འ, ར and ལ both are found, and each word has its
  own. The table has the words that have one of them 50 times more often.
- **ཅེས and ཞེས agree across a shad.** After a vowel and a shad, BoCorpus has ཞེས 73% of the
  time, ཤེས 26% and ཅེས 1%. After ག or ད it has ཅེས 92% of the time. After ན, ར, ལ and བ it has both,
  so the rule says nothing there.
- **The neighbours tell a mistake from a chance meeting.** A rare pair of syllables is
  mostly two words side by side. Without that test, about one suggestion in eight was
  right in reviewed transcriptions.

## How well it does

The table of particles was made from half of the texts of BoCorpus and tried on the other
half. "Departs" is how often the text does not have what the rule asks for.

| Rule | Departs | Places it objects to |
|---|---|---|
| GRA-PA | 0.2% | 14,685 |
| GRA-WISH | 0.3% | 54 |
| GRA-ZHING | 0.6% | 611 |
| GRA-CASE | 1.9% | 2,107 |
| GRA-CES | 2.1% | 2,352 |

GRA-CASE is the least sure: a genitive may well come before a verb that is used as a noun.

On the validation and test splits of
[tibetan-spelling-correction-dataset](https://huggingface.co/datasets/BDRC/tibetan-spelling-correction-dataset):

| Rule | The reviewer's change | Another change | Left as it was |
|---|---|---|---|
| MIS-WORD | 22 | 8 | 63 |
| MIS-SANSKRIT | 4 | 2 | 7 |
| GRA-PA | 32 | 15 | 276 |
| GRA-CASE | 2 | 0 | 15 |
| GRA-CES | 0 | 1 | 5 |
| GRA-ZHING | 0 | 0 | 5 |
| GRA-WISH | 0 | 0 | 0 |

Much of what was left is a mistake all the same (བཀའ་རྩལ for བཀའ་སྩལ, གྲུབ་ཆེན་བརྒྱད་ཀྱི་བསྐོར་བ), so
these figures say little about how often the rules are wrong.

## Consequences

- GRA-PA often repeats what the particle pass says. It also works where a word was not
  recognized as a particle, and needs no segmenter.
- The table of words was made with its own corpus: a mistake that many texts share is
  taken for a spelling, and is not found.

## Left out

- **Any rare pair with a common one beside it**, with no word list: mostly passing phrases,
  which the `parallel` pass judges better.
- **Rare Sanskrit syllables in general.** Mantras have too many good forms.
- **བཀྲ་ཤིས་པ་ཤོག and རོལ་པ་མཛོད**: here པ is right.
