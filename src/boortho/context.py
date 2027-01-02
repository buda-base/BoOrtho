"""The context pass: a syllable that is well spelt, but does not belong where it stands.

The other passes look for one kind of mistake: a near letter, a homophone, a verb in
the wrong tense. This one asks a model that reads the whole passage, on both sides,
about all of them at once. For each syllable the model compares what is written with
the spellings it can be confused with: near letters, other forms of the same verb,
other case particles.

Give it whole texts. Of single lines it finds less than half as much, because it has no
passage to read.

It only suggests. The model knows what a corpus usually writes, not what the author
meant, and a house style or a rare word looks like a mistake to it.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Protocol

from boortho.canonical import CanonicalText
from boortho.changelog import SUGGESTED, RuleRef
from boortho.grammar import SHAD, syllables_and_shads
from boortho.passes import Proposal
from boortho.protect import NOT_TIBETAN, near_sanskrit


@dataclass(frozen=True)
class Better:
    """A spelling that fits better than the one written, and by how much (log10)."""

    spelling: str
    margin: float


class ContextModel(Protocol):
    """Anything that can read a passage and say which spelling belongs at each place."""

    def judge(self, syllables: Sequence[str]) -> list[Better | None]:
        """For each of `syllables` (a shad counts as one), what fits better, if anything."""


@dataclass(frozen=True)
class ContextRule:
    """The rule of the pass. `source` and `target` are an example."""

    id: str
    source: str
    target: str
    description: str
    note: str

    @property
    def ref(self) -> RuleRef:
        return RuleRef("context", self.id)


# How much better a spelling must fit to be suggested (log10).
MARGIN = 1.5

CONTEXT_RULE = ContextRule(
    id="CTX-SYLLABLE",
    source="མངུན",
    target="མདུན",
    description="another spelling fits the whole passage far better",
    note=f"Decided by a model from the context. The margin is {MARGIN} (log10).",
)


def context_proposals(
    text: str, model: ContextModel, disabled: Collection[str] = frozenset()
) -> list[Proposal]:
    """What the context pass proposes on `text`. Sanskrit, and what is near it, is left
    alone."""
    if CONTEXT_RULE.id in disabled:
        return []
    canonical = CanonicalText.of(text)
    places = syllables_and_shads(canonical.text)
    found = model.judge([syllable for syllable, _, _ in places])
    proposals = []
    for (syllable, start, end), better in zip(places, found, strict=True):
        if better is None or better.margin <= MARGIN or syllable == SHAD:
            continue
        if NOT_TIBETAN.search(syllable) or near_sanskrit(canonical.text, start, end):
            continue
        start, end = canonical.original_span(start, end)
        source, target = text[start:end], better.spelling
        proposals.append(
            Proposal(start, end, source, target, SUGGESTED, CONTEXT_RULE.ref)
        )
    return proposals
