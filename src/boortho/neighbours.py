"""Particles that nearly always have one form beside a given word.

After གསུངས it is ཤིང, not ཞིང; after གུས it is པ, not བ; before བསྐོར it is ཀྱིས, not ཀྱི. The
form often depends on the word, not only on its last letter, so a table says which
one a corpus has: `data/neighbours.tsv`, made by `scripts/build_neighbours.py`.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
from importlib.resources import files

from boortho.lexicon_format import read_lexicon_file
from boortho.protect import NOT_TIBETAN
from boortho.syllables import is_open

SHAD = "།"  # stands for any end of phrase

ZHING, CASE, PA, WISH, QUOTE = "GRA-ZHING", "GRA-CASE", "GRA-PA", "GRA-WISH", "GRA-CES"

AGENTIVE = {"གི": "གིས", "ཀྱི": "ཀྱིས", "གྱི": "གྱིས", "ཡི": "ཡིས"}
GENITIVE = {agentive: genitive for genitive, agentive in AGENTIVE.items()}
_BA = {"པ": "བ", "པར": "བར", "པའི": "བའི", "པས": "བས"}
_PA = {ba: pa for pa, ba in _BA.items()}

# After ཞིང, these make it the noun: a field, a realm.
_REALM = frozenset(
    "དུ ལ གི གིས ན ནས དང ཁམས དེ འདི ཀུན རྣམས སུ པ པའི ལས རབ གང ཐམས བཀོད དེར འདིར སྐྱོང ས དག ཁ "
    "མཆོག ཡོངས བཟང རྒྱ མཆོད སྤྱན བཅུ བཅུའི འདིའི དེའི ནི ཡང ལྤགས སྐྱེས རྡུལ ཆེན བསྡུ ལྷ ཁང ཞིང གཞན "
    "གཅིག ཐ འཇིག".split()
)
# བར is also "between, until". Before these it is the particle.
_VERBS_AFTER_BAR = frozenset(
    "བྱ བྱེད འགྱུར གྱུར ཤོག མཛོད བྱས བགྱི མཛད གསུངས བྱའོ".split()
)
# Both པ and བ are right after these: they once ended in ད.
_EITHER = frozenset("འགྱུར གྱུར བྱུང འབྱུང".split())
_NOT_BEFORE_PA = _EITHER | {SHAD, *AGENTIVE, *GENITIVE}
_AFTER_G_D, _AFTER_OTHERS = "ཅེས", "ཞེས"


def looks_at(words: Sequence[str], i: int) -> tuple[str, str, str] | None:
    """What a rule reads at `words[i]`: its id, the word beside, and the form that
    is written. None if the word is no concern of these rules."""
    word = words[i]
    near = words[i - 1] if i else SHAD
    a, b, c = [*words[i + 1 : i + 4], SHAD, SHAD, SHAD][:3]
    if near == SHAD or NOT_TIBETAN.search(near):
        return None
    if word in ("ཅིང", "ཤིང") or (word == "ཞིང" and a not in _REALM):
        return ZHING, near, word
    if word in AGENTIVE or word in GENITIVE:
        if a == SHAD:
            return None
        return CASE, f"{a}་{b}", "གི" if word in AGENTIVE else "གིས"
    if word in _BA or word in _PA:
        if word in ("པ", "བ", "པར", "བར") and _is_wish(a, b, c):
            return WISH, near, "པར" if word.endswith("ར") else "པ"
        if near in _NOT_BEFORE_PA or near.endswith("འི"):
            return None
        if (word == "བར" and a not in _VERBS_AFTER_BAR) or a == "དན":  # བ་དན, a banner
            return None
        return PA, near, "པ" if word in _BA else "བ"
    return None


def _is_wish(a: str, b: str, c: str) -> bool:
    return (a in ("མཛོད", "ཤོག") and b == SHAD) or (a, b, c) == ("གྱུར", "ཅིག", SHAD)


def neighbour_rules(words: Sequence[str], i: int) -> list[tuple[str, str]]:
    """The rules that `words[i]` does not follow, and what each asks for."""
    word = words[i]
    if word in (_AFTER_G_D, _AFTER_OTHERS):
        right = _quote(words, i)
        return [(QUOTE, right)] if right not in (None, word) else []
    seen = looks_at(words, i)
    if seen is None or word == "ཤིང":  # which is also wood, a tree
        return []
    rule, key, form = seen
    right = neighbours().get((rule, key))
    if right in (None, form):
        return []
    if rule == CASE:
        return [(rule, AGENTIVE[word])]
    if rule == PA:
        return [(rule, (_BA if word in _BA else _PA)[word])]
    if rule == WISH:
        return [(rule, f"{word}ར")]
    return [(rule, right)]


def _quote(words: Sequence[str], i: int) -> str | None:
    """ཅེས or ཞེས, after a word and a shad. Where the word may once have ended in ད,
    or ends in བ, the texts have both."""
    j = i - 1
    while j >= 0 and words[j] == SHAD:
        j -= 1
    if j < 0 or j == i - 1 or NOT_TIBETAN.search(words[j]):
        return None
    word = words[j]
    if word[-1] in "གད" and len(word) > 1:
        return _AFTER_G_D
    return _AFTER_OTHERS if word[-1] in "འངམས" or is_open(word) else None


@lru_cache(maxsize=1)
def neighbours() -> dict[tuple[str, str], str]:
    """(rule id, the word beside) -> the form it has there."""
    text = read_lexicon_file(files("boortho") / "data" / "neighbours.tsv")
    rows = (line.split("\t") for line in text.splitlines() if line[:1] not in ("", "#"))
    return {(rule, key): right for rule, key, right, *_ in rows}
