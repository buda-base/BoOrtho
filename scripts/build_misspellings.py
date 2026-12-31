"""Write `src/boortho/data/misspellings.tsv`: words that are nearly always spelt otherwise.

Usage, on a machine with some processors and 16 GB of memory::

    pip install numpy pyarrow
    python scripts/build_misspellings.py CORPUS CLUSTERS WORDS...

CORPUS is a parquet file with a `text` column, or a directory of .txt files, one text
in each. CLUSTERS says how often Sanskrit has some consonants together: a header, then
rows that start with them in IAST (`pr`) and have the number in the third column. The
published table was made with the Sanskrit texts of GRETIL, 52 million syllables. WORDS are word lists: the first column of each file is a word. The published
table was made with BoCorpus and the word lists that botok downloads.

A `word` row is two syllables that the corpus has a few times, and that are nearly
always written with another letter. It takes:

- a word of the lists, of two syllables, one letter away, 20 times more common and
  found at least 50 times. It may have an ending: གཅིག་པུར. For a word found 700 times,
  10 times more common is enough;
- that the letter is what is rare: the wrong syllable is not simply rarer everywhere;
- the same words before and after both spellings. This is what tells a mistake from
  two words that happen to meet;
- that no word of the lists has the two syllables as they are written;
- that the wrong syllable does not belong to the word beside it, as in ཤེས་རབ་ཡུམ, where
  རབ་ཡུམ is not a mistake for ཡབ་ཡུམ.

A `sanskrit` row is one syllable with a letter that Tibetan readers confuse in stacks
(ང and ད, ན and ཎ), when the other spelling is much more common.

A `stack` row is a stack of letters that both the Sanskrit texts and the corpus nearly
always have with another letter. The corpus has a say because mantras have stacks that
no Sanskrit text has, as in ཨརྑྷཾ: these are in many texts, and stay.
"""

from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from collections.abc import Iterator
from itertools import product
from math import log10
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from boortho.canonical import canonicalize
from boortho.grammar import SHAD, syllables_and_shads
from boortho.lookalikes import plain
from boortho.protect import NOT_TIBETAN
from boortho.syllables import is_open

TARGET = Path(__file__).parents[1] / "src/boortho/data/misspellings.tsv"
SEEN = 50  # times the right word must be in the corpus
RATIO = 20  # and how many times more than the wrong one
COMMON, COMMON_RATIO = 700, 10  # the same, for a very common word
LIFT = 2.0  # log10: how much of that is not due to the syllable being rarer
FIT = 0.0  # log10: how well the wrong word's neighbours suit the right one
TEXTS = 2  # texts that must have the wrong word
CUT = 0.25  # share of the places where the wrong syllable is in another word
SANSKRIT_SEEN, SANSKRIT_RATIO = 100, 8
SANSKRIT_LETTERS = (("ང", "ད"), ("ད", "ང"), ("ན", "ཎ"))
REAL_SANSKRIT = frozenset(("མུདྒ",))  # mudga, and mudgara
# A letter of a stack -> the one that is written for it by mistake. A wrong ཊ or ཌ is
# not looked for: ཊ may stand for གས, and mantras have ཌ where Sanskrit has ད.
NEAR = {"ང": "ད", "ད": "ང", "ན": "ཎ", "ཎ": "ན", "ཊ": "ཏ", "ཋ": "ཐ", "ཌ": "ད", "ཤ": "ཥ", "ཥ": "ཤ"}
# Times the right stack must be found, in both, and how many times more than the wrong.
STACK_SEEN, STACK_RATIO, SANSKRIT_STACK_RATIO = 50, 8, 100
SANSKRIT_MOST = 200  # times the Sanskrit texts may have the wrong stack
IAST = dict(
    zip(
        "ཀཁགངཅཆཇཉཊཋཌཎཏཐདནཔཕབམཙཚཛཝཡརལཤཥསཧ",
        "k kh g ṅ c ch j ñ ṭ ṭh ḍ ṇ t th d n p ph b m c ch j v y r l ś ṣ s h".split(),
    )
)
PRIOR = 20
ENDINGS = ("ར", "འི", "ས")
EITHER = ("ཀ", "ག")  # both are written: སྙིང་ཀའི, སྙིང་གའི
BITS = 17  # of the number of a syllable, so that three fit in 64
# Particles and other small words, which stand next to anything.
SMALL = frozenset(
    "པ བ པོ བོ མ མོ པར བར པའི བའི པས བས ཅན མེད གི ཀྱི གྱི ཡི གིས ཀྱིས གྱིས ཡིས ལ ལས ན ནས དུ "
    "ཏུ སུ རུ དང མི ནི ཡང ཀྱང འང ཏེ སྟེ དེ འདི དེའི དེར དེས ཡིན ཡོད རང ཅིང ཞིང ཤིང རྣམས དག "
    "ཉིད ཞེས ཅེས ཤེས ཅིག ཞིག ཤིག ཏོ ངོ ནོ རོ ལོ སོ འོ དོ གོ པའོ བའོ".split()
)


def texts(path: Path) -> Iterator[str]:
    if path.is_dir():
        for file in sorted(path.rglob("*.txt")):
            yield file.read_text(encoding="utf-8")
        return
    import pyarrow.parquet as pq

    for batch in pq.ParquetFile(path).iter_batches(batch_size=4, columns=["text"]):
        yield from (text or "" for text in batch.column(0).to_pylist())


def syllables(text: str) -> tuple[list[str], np.ndarray]:
    """The distinct syllables of a text, and the text as numbers in that list."""
    seen: dict[str, int] = {}
    found = [w for w, _, _ in syllables_and_shads(canonicalize(text))]
    ids = [seen.setdefault(w, len(seen)) for w in found]
    return list(seen), np.array(ids, np.int64)


class Corpus:
    """A corpus as one array of numbers. 0 is an end of phrase."""

    def __init__(self, path: Path, processes: int) -> None:
        numbers = {SHAD: 0}
        parts, places = [], []
        with Pool(processes) as pool:
            for i, (words, ids) in enumerate(pool.imap(syllables, texts(path))):
                here = [numbers.setdefault(w, len(numbers)) for w in words]
                parts += [np.array([*here, 0], np.int64)[ids], np.zeros(3, np.int64)]
                places.append(np.full(len(ids) + 3, i, np.int32))
        if len(numbers) >= 1 << BITS:
            raise ValueError("too many distinct syllables")
        self.ids, self.text = np.concatenate(parts), np.concatenate(places)
        self.numbers, self.words = numbers, list(numbers)
        self.times = np.bincount(self.ids, minlength=len(numbers))
        self.total = int(self.times[1:].sum())
        self.pairs = (self.ids[:-1] << BITS) + self.ids[1:]
        self.counts = {
            2: np.unique(self.pairs, return_counts=True),
            3: np.unique(
                (self.pairs[:-1] << BITS) + self.ids[2:], return_counts=True
            ),
        }

    def count(self, *ids: int) -> int:
        key = 0
        for i in ids:
            key = (key << BITS) + int(i)
        keys, times = self.counts[len(ids)]
        at = np.searchsorted(keys, key)
        return int(times[at]) if at < len(keys) and keys[at] == key else 0

    def fit(self, near: int, seen: int, times: int) -> float:
        """How much more than by chance `near` is beside a word: it was `seen` there,
        out of `times` (log10)."""
        chance = self.times[near] / self.total
        return log10((seen + PRIOR * chance) / (times + PRIOR) / chance)


def word_pairs(paths: list[Path]) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
    """The words of two syllables, and every two syllables inside a word."""
    words, inside = set(), set()
    for path in paths:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if line[:1] == "#":
                continue
            parts = re.findall("[ཀ-\u0fbc]+", canonicalize(line.split("\t")[0]))
            inside.update(zip(parts, parts[1:]))
            if len(parts) == 2 and not SMALL & {*parts}:
                words.add((parts[0], parts[1]))
    return words, inside


def with_endings(pairs: set[tuple[str, str]]) -> set[tuple[str, str]]:
    """The pairs that end in a vowel, with what may be attached to them."""
    return {
        (a, b.removesuffix("འ") + ending)
        for a, b in pairs
        if b not in EITHER and (is_open(b) or b[-1] == "འ")
        for ending in ENDINGS
    }


def same_word(a: str, b: str) -> bool:
    """Whether only what is attached to them differs: ཟེའི, ཟེའུ."""
    return a[:-1] == b[:-1] and a[-2:-1] == "འ"


def enough(right: str, right_times: int, times: int) -> bool:
    """Whether the right word is so much more common that the other one is a mistake."""
    if right_times >= COMMON and not NOT_TIBETAN.search(right):
        return right_times >= COMMON_RATIO * times
    return right_times >= RATIO * times


def shapes(word: str) -> set[str]:
    """`word`, and `word` without one of its letters."""
    word = plain(word)
    return {word, *(word[:i] + word[i + 1 :] for i in range(len(word)))}


def near(a: str, b: str) -> bool:
    """Whether two different syllables have at most one letter of difference."""
    a, b = plain(a), plain(b)
    if abs(len(a) - len(b)) > 1:
        return False
    k = 0
    while k < min(len(a), len(b)) and a[k] == b[k]:
        k += 1
    return a[k + 1 :] == b[k + 1 :] or a[k:] == b[k + 1 :] or a[k + 1 :] == b[k:]


def wrong_words(
    corpus: Corpus, words: set[tuple[str, str]], inside: set[tuple[str, str]]
) -> dict[str, tuple[str, int, int]]:
    """wrong word -> the right one, and how often the corpus has each."""
    listed = inside | with_endings(inside)
    words = words | with_endings(words)
    # The right words, by what stays and by the shape of what changes.
    index = defaultdict(list)
    for pair in words:
        ids = [corpus.numbers.get(w) for w in pair]
        if None in ids or (times := corpus.count(*ids)) < SEEN:
            continue
        for side in (0, 1):
            for shape in shapes(pair[side]):
                index[side, ids[1 - side], shape].append((ids[side], times))
    keys, all_times = corpus.counts[2]
    rare = (all_times >= 2) & (all_times <= all_times.max() // COMMON_RATIO)
    found = defaultdict(list)
    kept = {k[1] for k in index}
    keep = np.zeros(len(corpus.words), bool)
    keep[list(kept)] = True
    rare &= keep[keys >> BITS] | keep[keys & ((1 << BITS) - 1)]
    for key, times in zip(keys[rare].tolist(), all_times[rare].tolist()):
        pair = key >> BITS, key & ((1 << BITS) - 1)
        if 0 in pair or (corpus.words[pair[0]], corpus.words[pair[1]]) in listed:
            continue
        for side in (0, 1):
            wrong, other = pair[side], pair[1 - side]
            if not keep[other] or corpus.words[wrong] in SMALL:
                continue
            for right, right_times in {
                c
                for s in shapes(corpus.words[wrong])
                for c in index.get((side, other, s), ())
            }:
                spelt = corpus.words[wrong], corpus.words[right]
                if right == wrong or same_word(*spelt):
                    continue
                if not enough(corpus.words[other] + spelt[1], right_times, times):
                    continue
                if not near(corpus.words[wrong], corpus.words[right]):
                    continue
                rarer = corpus.times[right] / corpus.times[wrong]
                lift = log10(right_times / times / rarer)
                if lift >= LIFT:
                    found[key].append((lift, side, right, right_times, times))
    order = np.argsort(corpus.pairs, kind="stable")
    ordered = corpus.pairs[order]
    rows = {}
    for key, candidates in found.items():
        places = order[
            np.searchsorted(ordered, key) : np.searchsorted(ordered, key, "right")
        ]
        if len(set(corpus.text[places].tolist())) < TEXTS:
            continue
        pair = key >> BITS, key & ((1 << BITS) - 1)
        best = None
        for lift, side, right, right_times, times in candidates:
            new = (right, pair[1]) if side == 0 else (pair[0], right)
            if _cuts(corpus, places[:200], side, inside) > CUT:
                continue
            fits = []
            for p in places[:200].tolist():
                before, after = int(corpus.ids[p - 1]) if p else 0, int(corpus.ids[p + 2])
                if before:
                    seen = corpus.count(before, *new)
                    fits.append(corpus.fit(before, seen, right_times))
                if after:
                    seen = corpus.count(*new, after)
                    fits.append(corpus.fit(after, seen, right_times))
            fit = sum(fits) / min(len(places), 200)
            if fits and fit >= FIT and (best is None or fit + lift > best[0]):
                best = fit + lift, new, times, right_times
        if best:
            _, new, times, right_times = best
            wrong = "་".join(corpus.words[i] for i in pair)
            rows[wrong] = "་".join(corpus.words[i] for i in new), times, right_times
    return rows


def _cuts(
    corpus: Corpus, places: np.ndarray, side: int, inside: set[tuple[str, str]]
) -> float:
    """How often the wrong syllable makes a word with the syllable on its other side."""
    first = places - 1 if side == 0 else places + 1
    pairs = zip(corpus.ids[first].tolist(), corpus.ids[first + 1].tolist())
    return sum((corpus.words[a], corpus.words[b]) in inside for a, b in pairs) / len(places)


def wrong_sanskrit(corpus: Corpus) -> dict[str, tuple[str, int, int]]:
    rows = {}
    for word, number in corpus.numbers.items():
        if not NOT_TIBETAN.search(word) or word in REAL_SANSKRIT:
            continue
        times = int(corpus.times[number])
        right = [
            (int(corpus.times[corpus.numbers[other]]), other)
            for a, b in SANSKRIT_LETTERS
            for m in re.finditer(f"{a}(?![ཿཾ]|$)", word)
            if (other := word[: m.start()] + b + word[m.end() :]) in corpus.numbers
        ]
        most, best = max(right, default=(0, ""))
        if times >= 2 and most >= max(SANSKRIT_SEEN, SANSKRIT_RATIO * times):
            rows[word] = best, times, most
    return rows


def lowered(letter: str) -> str:
    """The form of a letter under another one."""
    return chr(ord(letter) + 0x50)


def clusters(path: Path) -> dict[str, int]:
    """Consonants in IAST -> how often Sanskrit texts have them together."""
    rows = [line.split("\t") for line in path.read_text("utf-8").splitlines()[1:]]
    return {row[0]: int(row[2]) for row in rows}


def wrong_stacks(corpus: Corpus, sanskrit: dict[str, int]) -> dict[str, tuple[str, int, int]]:
    near = NEAR | {lowered(a): "".join(map(lowered, b)) for a, b in NEAR.items()}
    iast = IAST | {lowered(a): b for a, b in IAST.items()} | {"ྺ": "v", "ྻ": "y", "ྼ": "r"}
    seen: Counter[str] = Counter()
    for word, number in corpus.numbers.items():
        if NOT_TIBETAN.search(word):
            for stack in re.findall("[ཀ-ཬ][ྍ-ྼ]+", word):
                seen[stack] += int(corpus.times[number])

    def in_sanskrit(stack: str) -> int:
        if len(stack) == 2 and stack[0] in "གཛཌདབ" and stack[1] == "ྷ":
            return 10**6  # one letter: gh, jh, ḍh, dh, bh
        return sanskrit.get("".join(iast.get(c, "?") for c in stack), 0)

    right = defaultdict(list)
    for good, times in seen.items():
        known = in_sanskrit(good)
        if min(times, known) < STACK_SEEN:
            continue
        most = min(SANSKRIT_MOST, known // SANSKRIT_STACK_RATIO)
        for letters in product(*(c + near.get(c, "") for c in good)):
            bad = "".join(letters)
            if bad != good and seen[bad] * STACK_RATIO <= times and in_sanskrit(bad) <= most:
                right[bad].append((times, good))
    return {bad: (max(x)[1], seen[bad], max(x)[0]) for bad, x in right.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("corpus", type=Path)
    parser.add_argument("clusters", type=Path)
    parser.add_argument("words", type=Path, nargs="+")
    parser.add_argument("-j", "--processes", type=int, default=8)
    parser.add_argument("-o", "--output", type=Path, default=TARGET)
    args = parser.parse_args()
    corpus = Corpus(args.corpus, args.processes)
    tables = {
        "sanskrit": wrong_sanskrit(corpus),
        "stack": wrong_stacks(corpus, clusters(args.clusters)),
        "word": wrong_words(corpus, *word_pairs(args.words)),
    }
    lines = [
        "# Words that are nearly always written with another letter.",
        "# Made by scripts/build_misspellings.py from BoCorpus, GRETIL and botok's word lists.",
        "# kind\twritten\tright\ttimes the corpus has the first, and the second",
    ]
    for kind, rows in tables.items():
        for wrong, (right, times, most) in sorted(rows.items()):
            lines.append(f"{kind}\t{wrong}\t{right}\t{times}\t{most}")
        print(f"{kind}: {len(rows)} rows")
    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
