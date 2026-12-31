"""The misspelling pass: words that are nearly always written with another letter.

བྱང་ཆུབ is found 284,000 times in a corpus and བྱུང་ཆུབ 45, always where བྱང་ཆུབ would be. A
table lists such words, and Sanskrit syllables where ང and ད, or ན and ཎ, were
confused (ངྷརྨ for དྷརྨ). It also lists stacks of letters that Sanskrit does not have, for
syllables that no corpus has yet. See `scripts/build_misspellings.py`. No model is
needed.

It only suggests: the two syllables can also be the end of one word and the start of
another.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files

from boortho.canonical import CanonicalText
from boortho.changelog import SUGGESTED, RuleRef
from boortho.grammar import syllables_and_shads
from boortho.lexicon_format import read_lexicon_file
from boortho.passes import Proposal
from boortho.protect import NOT_TIBETAN

# What can be attached to a word that ends in a vowel, and does not change it.
_ATTACHED = re.compile("(?:འི|འོ|འང|འམ)+$")
_STACK = re.compile("[ཀ-ཬ][ྍ-ྼ]+")
_ONLY_FIRST = "ངྷ"  # inside a syllable it is right: སིངྷ, a lion
_CONTRACTION = re.compile("[ིེོ]ུ|ུ[ིེོ]|༹")  # དངྲོུབ, for དངོས་གྲུབ


@dataclass(frozen=True)
class MisspellingRule:
    """One kind of row of the table. `source` and `target` are an example."""

    id: str
    kind: str
    source: str
    target: str
    description: str

    @property
    def ref(self) -> RuleRef:
        return RuleRef("misspelling", self.id)


MISSPELLING_RULES = (
    MisspellingRule(
        "MIS-WORD",
        "word",
        "བྱུང་ཆུབ",
        "བྱང་ཆུབ",
        "this word is nearly always written with another letter",
    ),
    MisspellingRule(
        "MIS-SANSKRIT",
        "sanskrit",
        "ངྷརྨ",
        "དྷརྨ",
        "a Sanskrit syllable that is nearly always written with another letter",
    ),
    MisspellingRule(
        "MIS-STACK",
        "stack",
        "སིངྔྷིར",
        "སིདྡྷིར",
        "Sanskrit does not have these letters together, and has near ones",
    ),
)
_STACKS = MISSPELLING_RULES[-1]


def misspelling_proposals(
    text: str, disabled: Collection[str] = frozenset()
) -> list[Proposal]:
    """What the misspelling pass proposes on `text`."""
    canonical = CanonicalText.of(text)
    found = syllables_and_shads(canonical.text)
    table = misspellings()
    proposals = []
    done = 0  # the end of the last proposal: two of them never overlap
    for i, (word, start, end) in enumerate(found):
        options = [(word, end)]
        if i + 1 < len(found):
            following, _, last = found[i + 1]
            options.insert(0, (f"{word}་{following}", last))
        for written, stop in options:
            if start < done:
                continue
            attached = ""
            if written not in table and (particle := _ATTACHED.search(written)):
                attached = particle[0]
                written = written[: particle.start()]
            if written in table:
                rule, target = table[written]
            else:
                rule, target = _STACKS, _possible_stacks(written)
                if target == written:
                    continue
            if rule.id in disabled:
                continue
            first, last = canonical.original_span(start, stop)
            proposals.append(
                Proposal(first, last, text[first:last], target + attached, SUGGESTED, rule.ref)
            )
            done = stop
    return proposals


def _possible_stacks(word: str) -> str:
    """`word` with near stacks in place of those that Sanskrit does not have."""
    if "་" in word or not NOT_TIBETAN.search(word) or _CONTRACTION.search(word):
        return word
    table = stacks()

    def right(stack: re.Match[str]) -> str:
        if stack[0] == _ONLY_FIRST and stack.start():
            return stack[0]
        return table.get(stack[0], stack[0])

    return _STACK.sub(right, word)


@lru_cache(maxsize=1)
def misspellings() -> dict[str, tuple[MisspellingRule, str]]:
    """What is written -> the rule, and the right spelling."""
    rules = {rule.kind: rule for rule in MISSPELLING_RULES if rule is not _STACKS}
    return {bad: (rules[kind], good) for kind, bad, good in _rows() if kind in rules}


@lru_cache(maxsize=1)
def stacks() -> dict[str, str]:
    """A stack that Sanskrit does not have -> the near one that it has."""
    return {bad: good for kind, bad, good in _rows() if kind == _STACKS.kind}


def _rows() -> Iterator[tuple[str, str, str]]:
    text = read_lexicon_file(files("boortho") / "data" / "misspellings.tsv")
    for line in text.splitlines():
        if line[:1] not in ("", "#"):
            kind, bad, good, *_ = line.split("\t")
            yield kind, bad, good
