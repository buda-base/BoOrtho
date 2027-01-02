# 12. Tables of words that are nearly always written one way

Date: 2026-12-31

## Decision

Two tables, each made beforehand from a corpus by a script, and used without a model.
Both only suggest, and neither runs by default.

**`misspelling`, a new pass.** Two syllables that are nearly always written with another
letter: བྱུང་ཆུབ for བྱང་ཆུབ, ཕུན་སམ for ཕུན་སུམ. A row needs a word of a word list that is 20 times more
common, one letter away, and found between the same words. The word may have an ending
(གཅིག་པུར), and 10 times is enough for a word found 700 times (ཉམ་ཐག, not ཉམས་ཐག). Rows for Sanskrit are for one
syllable, where ང and ད, or ན and ཎ, were confused: ངྷརྨ for དྷརྨ, མདྒ for མངྒ, མནྜལ for མཎྜལ.
Rows for stacks work in any syllable: ངྔྷ is not found in Sanskrit, and stands for དྡྷ.

**Six rules in `grammar`**, about the form of a particle beside a given word:

| Rule | Example |
|---|---|
| GRA-ZHING | གསུངས་ཞིང → གསུངས་ཤིང |
| GRA-PA | གུས་བར → གུས་པར |
| GRA-CASE | ལྷ་རྣམས་ཀྱི་བསྐོར་བ → ལྷ་རྣམས་ཀྱིས་བསྐོར་བ |
| GRA-AGENT | དེའི་སྤང་བར་བྱ → དེས་སྤང་བར་བྱ |
| GRA-WISH | རྒྱས་པ་མཛོད → རྒྱས་པར་མཛོད |
| GRA-CES | རྒྱལ་ལོ། །ཅེས → རྒྱལ་ལོ། །ཞེས |

`scripts/build_misspellings.py` and `scripts/build_neighbours.py` make the tables from any
corpus. The published ones come from
[BoCorpus](https://huggingface.co/datasets/openpecha/BoCorpus) and botok's word lists,
and for the stacks from the Sanskrit texts of [GRETIL](https://gretil.sub.uni-goettingen.de),
where the consonants found together were counted.

## Why

- **ཞིང after a verb** is hard to judge by its last letter, because ཞིང is also a realm:
  སངས་རྒྱས་ཞིང is right. So the rule only knows verbs that have ཅིང or ཤིང at least 30 times more
  often, and none that often ends a noun.
- **པ or བ** depends on the word: after ང, འ, ར and ལ both are found, and each word has its
  own. The table has the words that have one of them 50 times more often.
- **པ and བ also begin words**: བ་སྤུ, pores; བ་ལང, an ox; བས་མཐའ, the outskirts; པ་ཚབ, a name.
  After སངས་རྒྱས, བ་སྤུ is not the particle, and པ་སྤུ would be a mistake. After a shad or a case
  particle the particle cannot be, so what follows པ or བ there shows these words. GRA-PA
  leaves them alone: they were 1,294 of the 27,161 places it objected to in BoCorpus (5%).
  Some need two syllables to be known: བ་ཤ་ཀ is a plant, but དག་བ་ཤ་སྟག should have པ.
- **ཅེས and ཞེས agree across a shad.** After a vowel and a shad, BoCorpus has ཞེས 73% of the
  time, ཤེས 26% and ཅེས 1%. After ག or ད it has ཅེས 92% of the time. After ན, ར, ལ and བ it has both,
  so the rule says nothing there.
- **འི and ས sound alike** after པ, བ, དེ and others. Before some verbs with an agent the
  genitive is hardly ever right. The rule leaves out verbs that also start a noun:
  རྒྱལ་བའི་ལུང་བསྟན་པ is the prophecy of the Victor, and BoCorpus has both cases there (241
  with ས, 114 with འི). The reverse, ས for འི, cannot be told this way: པས is also "because".
- **Some verbs have the agentive whatever comes after them.** GRA-CASE looks at the verb
  and the next word. When it does not know the two, it now uses a row for the verb alone:
  ཟིན has the agentive 2,950 times and the genitive 104. Words that make a noun with the
  verb are found by counting, and are left alone: ཟིན་བྲིས, notes. Verbs that often start a
  noun, such as གསོལ or བསྟན, have no such row.
- **A stack must be rare in Sanskrit and in the corpus.** Mantras have stacks that no
  Sanskrit text has. ཨརྑྷཾ is in 96 texts of BoCorpus: it stays. བུངྔྷ is in 47, but དྡྷ is 25
  times more common than ངྔྷ. ངྷ inside a syllable stays too: སིངྷ, a lion.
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
| GRA-AGENT | 1.8% | 538 |
| GRA-CASE | 2.0% | 2,300 |
| GRA-CES | 2.1% | 2,352 |

GRA-CASE is the least sure: a genitive may well come before a verb that is used as a noun.
Of 40 places that GRA-AGENT objects to, about 30 looked like mistakes.

In all of BoCorpus, MIS-STACK finds 3,338 places that no row of the table has as a whole
syllable. 74% of them become a syllable that BoCorpus has at least 5 times. On the 110,000
Sanskrit syllables of a text of the Derge Tengyur (D4155), 28 have letters that no
Sanskrit text has together.

On the validation and test splits of
[tibetan-spelling-correction-dataset](https://huggingface.co/datasets/BDRC/tibetan-spelling-correction-dataset):

| Rule | The reviewer's change | Another change | Left as it was |
|---|---|---|---|
| MIS-WORD | 23 | 8 | 76 |
| MIS-SANSKRIT | 4 | 2 | 7 |
| MIS-STACK | 3 | 5 | 3 |
| GRA-PA | 32 | 15 | 276 |
| GRA-AGENT | 0 | 1 | 7 |
| GRA-CASE | 3 | 0 | 24 |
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
- **Common words that no list has**: about a third of what they added was wrong.
- **Syllables that the corpus does not have at all.** One letter away from a common word,
  the suggestion is nearly always right, but this is rare. Two letters away it is mostly wrong.
- **Rare Sanskrit syllables in general**, even with the same words on both sides: mantras
  have too many good forms, above all of long and short vowels.
- **བཀྲ་ཤིས་པ་ཤོག and རོལ་པ་མཛོད**: here པ is right.
