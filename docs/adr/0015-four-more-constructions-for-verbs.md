# 15. Four more constructions for verbs

Date: 2027-01-02

## Decision

The `grammar` pass knows four more constructions ([ADR 11](0011-verbs-agree-with-their-construction.md)
has the others). Like them, they only suggest.

| Rule | Construction | Takes | Departs | Places it objects to |
|---|---|---|---|---|
| GRA-MI | མི before the verb | present or future | 0.9% | 839 |
| GRA-NUS | ནུས or པར་ནུས after it | present or future | 2.1% | 137 |
| GRA-BZHIN | བཞིན་པ after it | present | 2.1% | 26 |
| GRA-JUG | དུ་འཇུག after it | present | 0.9% | 9 |

The figures are made as in ADR 11: the table from half of BoCorpus, tried on the other
half. They say that the texts follow the rules, not that each departure is a mistake.

## What the samples changed

Up to 40 places of each rule were read.

- **བཞིན** alone is "like" after a noun, in more than half of the places: ལེགས་བྱས་བཞིན. So
  the rule wants བཞིན་པ, and then all 26 are verbs.
- **ནུས** is a noun in ནུས་མཐུ and ནུས་ལྡན, which are left alone.
- **མི** had been left out by ADR 11, because it is also "person" and because མི་གཡེངས is
  common. It now has the guard that མ has: only some words may stand before it. There,
  the corpus has གཡེང 11 times more often than གཡེངས. With ནས after the verb, GRA-NAS
  alone speaks, as the two ask for opposites.
- In མི་གྲུབ་པ the negation may be what is wrong: མི་འགྲུབ་པ or མ་གྲུབ་པ. The rule gives the first,
  and its note says so.

## Words that are never suggested

A few forms of verbs are mostly another word: རང, སུམ, བཅུ, གཟུགས, གོ, གནང, བླག. Their count
says nothing of the verb, so the table no longer offers them. This also takes wrong
rows from older rules, such as གནོང་ནས → གནང་ནས.

## Consequences

They find little: about 12 places in a million syllables, 10 of them from GRA-MI.
