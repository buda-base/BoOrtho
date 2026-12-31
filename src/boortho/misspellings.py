"""The misspelling pass: words that are nearly always written with another letter.

བྱང་ཆུབ is found 284,000 times in a corpus and བྱུང་ཆུབ 45, always where བྱང་ཆུབ would be. A
table lists such words, and Sanskrit syllables where ང and ད, or ན and ཎ, were
confused (ངྷརྨ for དྷརྨ). See `scripts/build_misspellings.py`. No model is needed.

It only suggests: the two syllables can also be the end of one word and the start of
another.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files

from boortho.canonical import CanonicalText
from boortho.changelog import SUGGESTED, RuleRef
from boortho.grammar import syllables_and_shads
from boortho.lexicon_format import read_lexicon_file
from boortho.passes import Proposal


# What can be attached to a word that ends in a vowel, and does not change it.
_ATTACHED = re.compile("(?:འི|འོ|འང|འམ)+$")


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
)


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
            if written not in table:
                continue
            rule, target = table[written]
            if rule.id in disabled:
                continue
            first, last = canonical.original_span(start, stop)
            proposals.append(
                Proposal(first, last, text[first:last], target + attached, SUGGESTED, rule.ref)
            )
            done = stop
    return proposals


@lru_cache(maxsize=1)
def misspellings() -> dict[str, tuple[MisspellingRule, str]]:
    """What is written -> the rule, and the right spelling."""
    rules = {rule.kind: rule for rule in MISSPELLING_RULES}
    text = read_lexicon_file(files("boortho") / "data" / "misspellings.tsv")
    rows = (line.split("\t") for line in text.splitlines() if line[:1] not in ("", "#"))
    return {written: (rules[kind], right) for kind, written, right, *_ in rows}
