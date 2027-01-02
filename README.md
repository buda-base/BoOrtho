# BoOrtho

BoOrtho normalizes the spelling of a Tibetan text. It writes abbreviations out,
replaces archaic words and variant spellings by the forms modern readers
expect, finds lost tshegs and letters taken for similar ones, corrects homophones,
and gives particles the form their context calls for.

It never changes anything silently: each change is logged with its place in the
original text and the id of the rule behind it.

```python
>>> from boortho import normalize, explain
>>> result = normalize("སེམས་ཅན་ཐཾད་")
>>> result.text
'སེམས་ཅན་ཐམས་ཅད་'
>>> change = result.change_log[0]
>>> change.source, change.target, change.start, change.rule_id
('ཐཾད', 'ཐམས་ཅད', 8, 'ABB-0090')
>>> explain("ABB-0090").note
'entire, all, whole, everything, everybody'

```

## Install

```bash
pip install git+https://github.com/WeBuddhist/BoOrtho.git
```

BoOrtho needs Python 3.10 or later. It finds words with
[botok](https://github.com/OpenPecha/botok), which downloads its dictionary the
first time it is used.

## The passes

The rules are grouped in passes. Each pass works on the text the pass before it
wrote, always in this order:

| | Pass | What it does | By default |
|---|---|---|---|
| 1 | `visarga` | tells a visarga (ཿ) from a terma shad (༔) where one is written for the other | no |
| 2 | `abbreviation` | writes abbreviations (*bskungs yig*) out in full | yes |
| 3 | `tsheg` | finds a tsheg that was lost, or put inside a syllable | no |
| 4 | `parallel` | finds a syllable that other texts write otherwise in the same passage | no |
| 5 | `old-tibetan` | writes Old Tibetan spellings the classical way | no |
| 6 | `archaic` | replaces archaic words by their modern form | yes |
| 7 | `variant-spelling` | replaces a variant spelling by the familiar one | yes |
| 8 | `misspelling` | finds a word that is nearly always written with another letter | no |
| 9 | `look-alike` | finds a letter taken for another that looks like it | no |
| 10 | `homophone` | corrects a syllable that sounds right but is misspelt | no |
| 11 | `context` | finds a syllable that is well spelt but does not belong where it stands | no |
| 12 | `grammar` | finds a verb or a particle that does not suit the words around it | no |
| 13 | `particle` | gives a particle the form the syllable before calls for | no |
| 14 | `punctuation` | writes shads, tshegs, spaces and line breaks the way modern editions do | no |

You choose the passes, never their order. [docs/rules.md](docs/rules.md) says
why each one runs where it does, and lists the rules.

```python
>>> from boortho import PASS_ORDER
>>> normalize("ཐཾད་", types="abbreviation").text
'ཐམས་ཅད་'
>>> normalize("ཐཾད་", types=["archaic", "particle"]).text
'ཐཾད་'

```

Only ask for `old-tibetan` on a text that has Old Tibetan spellings:

```python
>>> normalize("བཙན་པོའྀ་མྱིང་", types="old-tibetan").text
'བཙན་པོའི་མིང་'

```

`fix_visarga`, `fix_abbreviations`, `fix_tshegs`, `fix_parallels`, `fix_old_tibetan`,
`fix_archaic`, `fix_variants`, `fix_misspellings`, `fix_lookalikes`, `fix_homophones`,
`fix_context`, `fix_grammar`, `fix_particles` and `fix_punctuation` each run one pass.

### Visarga and terma shad

ཿ and ༔ look alike, and transcriptions of treasure texts often mix them up. The
`visarga` pass puts back the terma shad after Tibetan words, and the visarga in
the words that have one:

```python
>>> normalize("རྡོ་རྗེ་སེམས་དཔར་བསྐྱེདཿ ཀ༔ཐོག་དགོན།", types="visarga").text
'རྡོ་རྗེ་སེམས་དཔར་བསྐྱེད༔ ཀཿཐོག་དགོན།'

```

Sanskrit keeps its ཿ, and so do the syllables of mantras: treasure texts write
both ཧོཿ and ཧོ༔. See [ADR 8](docs/adr/0008-visarga-or-terma-shad.md).

### Tshegs

The `tsheg` pass finds the most common mistake of OCR, ལསོགས་པ for ལ་སོགས་པ, and the
reverse, སོ་གས་པ for སོགས་པ. It asks a small model that reads letters, and needs its
libraries:

```bash
pip install "boortho[tshegs] @ git+https://github.com/WeBuddhist/BoOrtho.git"
```

By default every change is only suggested, because in a manuscript this is often
how the scribe wrote it. For a text that comes out of OCR, `from_ocr=True` applies
the changes the model is sure of (`TSH-LOST`, `TSH-EXTRA`, `TSH-MOVED`) and still
only suggests the others (`TSH-LOST-MAYBE`, ...):

```python
from boortho import fix_tshegs

fix_tshegs(text)                 # suggestions, for a manuscript or a modern book
fix_tshegs(text, from_ocr=True)  # corrections, for the output of an OCR engine
```

Only tshegs are added or removed. Sanskrit and scribes' abbreviations are left
alone, and so is the last syllable of a text that stops without a tsheg or a shad:
give it whole pages rather than single lines. What it gains on real OCR is in
[ADR 7](docs/adr/0007-a-model-finds-lost-tshegs.md).

### Parallel passages

The `parallel` pass compares a text with a corpus, and suggests what other texts have
in the same passage: སྐུ་མདུན་དུ for སྐུ་མངུན་དུ. The corpus is yours. BoOrtho comes with
none, so first make an index of it:

```bash
pip install "boortho[parallels] @ git+https://github.com/WeBuddhist/BoOrtho.git"
boortho index my-corpus/ -o my-index       # every .txt file in it is one text
boortho normalize in.txt --types parallel --passages my-index --changes changes.jsonl
```

For a corpus in any other form, give the texts one by one:

```python
from boortho import build_index, fix_parallels

build_index((row["text"] for row in my_rows), "my-index")
fix_parallels(text, "my-index")
```

- Give it whole works or volumes: a reading counts once for each text that has it.
- A corpus of 154 million syllables takes a few minutes, 5 GB of memory and 12 GB of
  disk while it is sorted. Its index is 1.1 GB.
- The index of a private corpus is private too: with it, one can find out whether a
  passage is in the corpus.

It only ever suggests: about a quarter of what it finds is what a reviewer wrote, and
some of the rest are only differences between editions. See
[ADR 10](docs/adr/0010-other-texts-are-the-callers.md).

### Look-alike letters

The `look-alike` pass finds a letter that was taken for another one when a text was
typed or read: མངུན for མདུན, ལྷ་ལྔན for ལྷ་ལྡན. It tries the letters that typists are known to
confuse, and asks a language model whether the result fits the context better:

```bash
pip install "boortho[look-alikes] @ git+https://github.com/WeBuddhist/BoOrtho.git"
```

It only ever suggests, because about half of what it finds is right:
[ADR 9](docs/adr/0009-look-alike-letters-are-suggested.md). Use it for proofreading.

### Homophones

The `homophone` pass finds mistakes that no list can hold, because both
spellings are words: བརྟན for བསྟན. It asks two models which spelling fits the
context, and needs their libraries:

```bash
pip install "boortho[homophones] @ git+https://github.com/WeBuddhist/BoOrtho.git"
```

The models are downloaded from Hugging Face the first time the pass runs. They
run on a CPU, much more slowly than the other passes.

- A spelling of exactly the same sound is applied (`HOM-SAME`).
- One that differs by tone, aspiration, nasalization or vowel length is only
  suggested (`HOM-CLOSE`). `disable=["HOM-CLOSE"]` makes the pass twice as fast.

For example, སངས་རྒྱས་ཀྱི་བརྟན་པ་དར་ཞིང་རྒྱས་པར་གྱུར་ཅིག becomes
སངས་རྒྱས་ཀྱི་བསྟན་པ་དར་ཞིང་རྒྱས་པར་གྱུར་ཅིག

Give it whole texts rather than single phrases: with little context it is rarely
sure enough to change anything. སངས་རྒྱས་ཀྱི་བརྟན་པ་ལ་ཕྱག་འཚལ་ལོ། alone is left as it is.

It changes about 1 correct syllable in 1,000, and is less reliable on technical
texts, medical ones for example. See
[ADR 5](docs/adr/0005-a-model-corrects-homophones.md).

### Syllables that do not belong

The `context` pass asks a model that reads 512 syllables at once, on both sides, whether
each syllable belongs where it stands. It compares what is written with near letters, other
forms of the same verb and other case particles, so it finds some of what the other passes
look for one by one, and some of what they all miss:

```bash
pip install "boortho[context] @ git+https://github.com/WeBuddhist/BoOrtho.git"
```

The model is private for now: you need access to it on Hugging Face, and `hf auth login`.
Without it, give your own as `context_model`.

Give it whole texts: line by line it finds less than half as much. It only ever suggests,
and a little under half of what it finds is what a reviewer wrote. See
[ADR 13](docs/adr/0013-a-model-reads-the-whole-passage.md).

### Misspelt words

The `misspelling` pass has a table of words that a corpus nearly always writes with
another letter, and of Sanskrit syllables where ང and ད, or ན and ཎ, were confused:

```python
>>> from boortho import fix_misspellings
>>> [(c.source, c.target) for c in fix_misspellings("བྱུང་ཆུབ་དང་སརྦ་མདྒ་ལཾ།").change_log]
[('བྱུང་ཆུབ', 'བྱང་ཆུབ'), ('མདྒ', 'མངྒ')]

```

It also knows stacks of letters that Sanskrit does not have (ངྔྷ for དྡྷ), in any syllable.
The stacks that only mantras have are left alone.

It needs no model, and only suggests. The table can be made again from your own corpus
and word lists with `scripts/build_misspellings.py`. See
[ADR 12](docs/adr/0012-tables-of-words-that-are-nearly-always-written-one-way.md).

### Grammar

The `grammar` pass finds a verb in a form that the words around it do not take, such
as a past before པར་བྱ, and a few particles, such as ལས་སོགས for ལ་སོགས:

```python
>>> from boortho import fix_grammar
>>> [(c.source, c.target, c.rule_id) for c in fix_grammar("བཅིངས་པར་བྱ།").change_log]
[('བཅིངས་པར', 'བཅིང་བར', 'GRA-BYA')]

```

It needs no model and no other library. It only ever suggests: dictionaries and
authors do not agree on the tenses of every verb. A verb is only suggested when the
dictionaries and a corpus agree on it. The table can be made again from your own
corpus with `scripts/build_verb_forms.py`. See
[ADR 11](docs/adr/0011-verbs-agree-with-their-construction.md) and
[ADR 15](docs/adr/0015-four-more-constructions-for-verbs.md).

It also knows which form a particle nearly always has beside a given word (གུས་པ, not
གུས་བ; གསུངས་ཤིང, not གསུངས་ཞིང; དེས་སྤང་བར་བྱ, not དེའི་སྤང་བར་བྱ), and that ཅེས or ཞེས still agrees with the word before when
there is a shad between them. That table is made with `scripts/build_neighbours.py`. See
[ADR 12](docs/adr/0012-tables-of-words-that-are-nearly-always-written-one-way.md).

### Metre

In verse, the `particle` pass also suggests པ་ཡི for པའི (or the reverse) when that
gives a line the length of the lines around it. It never applies this:
[ADR 6](docs/adr/0006-the-metre-only-suggests.md).

### Punctuation and line breaks

The `punctuation` pass writes one sign for each mark, puts the spaces where modern
editions have them, and gives ག its shad at the end of a line of verse:

```python
>>> from boortho import fix_punctuation
>>> fix_punctuation("བདག་༄༅། །གི་ཡིད་ལ༑ བཀྲ་ཤིས།།དེ་དང།").text
'བདག་གི་ཡིད་ལ། བཀྲ་ཤིས། །དེ་དང་།'

```

In prose it writes one shad at the end of a sentence inside a text, and keeps two at the
end of a text or a chapter. To keep two everywhere, use `disable=["PUN-SENTENCE-SHAD"]`.

A final ག takes the place of a shad: `བདག` before a space has one, `བདག །` has two. Editions
are divided on གི, གུ, གེ and གོ, so these are left as they are unless you ask for the same:

```python
>>> fix_punctuation("འདི་ཡི་གི། དེ་ཡི་གི། །", ga_with_vowels=True).text
'འདི་ཡི་གི དེ་ཡི་གི །'

```

`layout` says what to do with line breaks: `"keep"` them (the default), write one
`"continuous"` text as on a pecha, or use `"modern"` lines, where each line of verse, each
text and each section starts a new one and prose stays one paragraph:

```python
>>> verse = "སངས་རྒྱས་ཆོས་དང་ཚོགས་ཀྱི་མཆོག་རྣམས་ལ། །བྱང་ཆུབ་བར་དུ་བདག་ནི་སྐྱབས་སུ་མཆི། །བདག་གིས་སྦྱིན་སོགས་བགྱིས་པའི་བསོད་ནམས་ཀྱིས། །འགྲོ་ལ་ཕན་ཕྱིར་སངས་རྒྱས་འགྲུབ་པར་ཤོག"
>>> print(fix_punctuation(verse, layout="modern").text)
སངས་རྒྱས་ཆོས་དང་ཚོགས་ཀྱི་མཆོག་རྣམས་ལ། །
བྱང་ཆུབ་བར་དུ་བདག་ནི་སྐྱབས་སུ་མཆི། །
བདག་གིས་སྦྱིན་སོགས་བགྱིས་པའི་བསོད་ནམས་ཀྱིས། །
འགྲོ་ལ་ཕན་ཕྱིར་སངས་རྒྱས་འགྲུབ་པར་ཤོག །

```

On the command line this is `boortho normalize --types punctuation --layout modern`, with
`--ga-with-vowels` for the other option. Both layouts join the lines of the text first, so keep the line breaks of a text that already has
modern ones. No letter is ever changed. See
[ADR 14](docs/adr/0014-punctuation-follows-what-the-corpus-agrees-on.md).

## Rules and their ids

Every rule has a persistent id, such as `ABB-0090` for a lexicon entry or
`PAR-GEN-KYI` for a particle rule. An id always means the same rule, and is
never reused. To find out what one means, use `explain(id)`,
`boortho explain ID` or [docs/rules.md](docs/rules.md).

A rule is either applied or only *suggested*: when a form could also be
something else, the change log reports it with the status `suggested` and the
text is left alone. [docs/corpus.md](docs/corpus.md) shows how the rules do on 600
million characters, and why some are only suggested.

## Configuration

Everything BoOrtho consults can be extended, replaced or switched off:

| To | Use |
|---|---|
| choose the passes | `types=["abbreviation", "archaic"]` |
| add your own entries | `lexicons={"abbreviation": "mine.tsv"}` (or a list of files) |
| use only your own entries | the same, with `replace=True` |
| switch rules off | `disable=["ABB-0090", "PAR-GEN-KYI"]` |
| extend the word lists | `word_lists={"da-drag": "mine.txt"}` |
| find words another way | `segmenter=...` (see `boortho.segment`) |
| apply the sure tsheg changes to an OCR text | `from_ocr=True` |
| use another model for tshegs | `tsheg_model=...` (see `boortho.tshegs`) |
| choose the texts to compare with | `passages="my-index"` (see `boortho.passage_index`) |
| use another model for the context pass | `context_model=...` (see `boortho.context`) |
| use another model for look-alikes | `syllable_model=...` (see `boortho.lookalikes`) |
| use another model for homophones | `spelling_model=...` (see `boortho.homophones`) |

When two entries have the same source, the last file given wins, and your
files win over the bundled one.

To normalize many texts, build one `Normalizer`, so that the lexicons are read
once:

```python
>>> from boortho import Normalizer
>>> normalizer = Normalizer(types="abbreviation", disable=["ABB-0090"])
>>> normalizer.normalize("ཐཾད་").text
'ཐཾད་'

```

### Lexicon files

A lexicon is a tab-separated UTF-8 file with a header:

| Column | Required | |
|---|---|---|
| `source` | yes | the form found in the text |
| `target` | yes | the form that replaces it |
| `ambiguous` | yes | `true` to suggest the change instead of applying it |
| `id` | no | the rule's id; without one, an entry is called `file:row` |
| `corpus` | no | how often [BoCorpus](docs/corpus.md) writes the source and the target (`12:340`) |
| `reference`, `note` | no | where the entry comes from, and comments |

An entry that ends in a vowel also matches with a particle attached: ཕུང་བོ →
ཕུང་པོ covers ཕུང་བོའི.

`boortho check mine.tsv` finds mistakes in it.

A word list has one word per line; lines starting with `#` are comments. The
lists are:

- `da-drag`: syllables with an unwritten second suffix ད;
- `visarga`: words written with ཿ, such as ཀཿཐོག;
- `fixed-expressions`: expressions the particle pass never touches, and that a
  lexicon entry never cuts in two;
- `final-sa`: forms that end in ས, to split a merged སྟེ correctly
  (དྲངསྟེ → དྲངས་ཏེ, but བྱུངསྟེ → བྱུང་སྟེ).

## Seeing without changing

- `lookup(form)` says what BoOrtho makes of one form.
- `find_matches(text)` lists every form it recognizes in a text.
- `particle_preview(text)` lists the particle changes it would make.

## Command line

```bash
boortho normalize in.txt -o out.txt --changes changes.jsonl
boortho normalize in.txt --types abbreviation,particle --disable PAR-GEN-KYI
boortho index my-corpus/ -o my-index
boortho particles in.txt --preview
boortho rules --types particle
boortho explain ABB-0090
boortho check mine.tsv
```

## Contributing

```bash
pip install -e ".[dev]"
pytest
boortho check
```

- **Adding a rule**: give it the next free id of its pass, add the id to
  `tests/data/rule_ids.txt` and add a case to `tests/data/cases/`.
- **Removing a lexicon entry**: move it to `src/boortho/lexicons/retired.tsv`
  and say why. Its id is never used again.
- **After any change to the rules**: run `python scripts/build_rule_docs.py`.

The vocabulary is in [GLOSSARY.md](GLOSSARY.md), and the decisions behind the
design in [docs/adr](docs/adr).

## License

MIT, see [LICENSE](LICENSE). Some rules and data come from elsewhere:

- the particle rules, from [BoSpell](docs/particles-provenance.md) (MIT);
- the Old Tibetan habits, from [botok](https://github.com/OpenPecha/botok)
  (Apache 2.0), after the tibetan-nlp project;
- the table of classical syllables, from
  [tibetan-spellchecker](https://github.com/eroux/tibetan-spellchecker) (CC0);
- the `final-sa` list, from the verb paradigms of
  [lucene-bo](https://github.com/buda-base/lucene-bo) (Apache 2.0).
