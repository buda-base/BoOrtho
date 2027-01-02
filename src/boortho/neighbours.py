"""Particles that nearly always have one form beside a given word.

After གསུངས it is ཤིང, not ཞིང; after གུས it is པ, not བ; before བསྐོར it is ཀྱིས, not ཀྱི. The
form often depends on the word, not only on its last letter, so a table says which
one a corpus has: `data/neighbours.tsv`, made by `scripts/build_neighbours.py`.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from functools import lru_cache
from importlib.resources import files

from boortho.lexicon_format import read_lexicon_file
from boortho.protect import NOT_TIBETAN
from boortho.syllables import is_open

SHAD = "།"  # stands for any end of phrase

ZHING, CASE, AGENT = "GRA-ZHING", "GRA-CASE", "GRA-AGENT"
PA, WISH, QUOTE = "GRA-PA", "GRA-WISH", "GRA-CES"

AGENTIVE = {"གི": "གིས", "ཀྱི": "ཀྱིས", "གྱི": "གྱིས", "ཡི": "ཡིས"}
GENITIVE = {agentive: genitive for genitive, agentive in AGENTIVE.items()}
_BA = {"པ": "བ", "པར": "བར", "པའི": "བའི", "པས": "བས"}
_PA = {ba: pa for pa, ba in _BA.items()}
# Words that take the genitive འི or the agentive ས, which sound alike after them.
_STEMS = "པ བ པོ བོ མོ མ དེ འདི ང ཁོ སུ རྗེ ཆེ བུ མི ལྷ བླ".split()
ATTACHED = {f"{stem}འི": f"{stem}ས" for stem in _STEMS}
_ATTACHED_AGENTIVE = frozenset(ATTACHED.values())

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
# Before these, པ or བ is the first syllable of a word: བ་སྤུ, pores; བ་ལང, an ox; པ་ཚབ, a name.
# Found in BoCorpus after a shad or a case particle, where the particle cannot be.
_NOUNS = {
    "བ": frozenset(
        "ལང སྤུ སྤུས སྤུར གླང གཅིན གམ མོ མོས མོར མེན ཚྭ བླ དན མཁལ སྤྲུ ག "
        "ཤ་ཀ ལེ་ཀ རུ་ར རི་ལུགས ཀུ་ལ ལིང ལིཾ ལིངྟ ལིནྟ ལིཾཏ ལི་ཏ".split()
    ),
    "བའི": frozenset("འོ་མ ལྕི་བ ལྕི་བས".split()),
    "བས": frozenset("མཐའ མཐར པ པར པས".split()),  # the outskirts; to use up
    "པ": frozenset("དན ཚབ གོར ཧོ ཏྲ ཊ ཎི རཾ ལཱ དྲ ཏི ཏ་ལ ཏོ་ལ ར་མ རི་ཝཱ".split()),
}
# Both པ and བ are right after these: they once ended in ད.
_EITHER = frozenset("འགྱུར གྱུར བྱུང འབྱུང".split())
_NOT_BEFORE_PA = _EITHER | {SHAD, *AGENTIVE, *GENITIVE}
_AFTER_G_D, _AFTER_OTHERS = "ཅེས", "ཞེས"


def looks_at(words: Sequence[str], i: int) -> Iterator[tuple[str, str, str]]:
    """What the rules read at `words[i]`: the id of each, the word beside, and the
    form that is written. For a case it is the verb with the word after it, then the
    verb alone, for when the table does not have the two."""
    word = words[i]
    near = words[i - 1] if i else SHAD
    a, b, c = [*words[i + 1 : i + 4], SHAD, SHAD, SHAD][:3]
    if a != SHAD and (word in ATTACHED or word in _ATTACHED_AGENTIVE):
        yield AGENT, f"{a}་{b}", "འི" if word in ATTACHED else "ས"
    if near == SHAD or NOT_TIBETAN.search(near):
        return
    if word in ("ཅིང", "ཤིང") or (word == "ཞིང" and a not in _REALM):
        yield ZHING, near, word
    elif word in AGENTIVE or word in GENITIVE:
        if a != SHAD and near != "མོད":  # མོད་ཀྱི, although
            form = "གི" if word in AGENTIVE else "གིས"
            yield CASE, f"{a}་{b}", form
            yield CASE, a, form
    elif word in _BA or word in _PA:
        if word in ("པ", "བ", "པར", "བར") and _is_wish(a, b, c):
            yield WISH, near, "པར" if word.endswith("ར") else "པ"
        elif near in _NOT_BEFORE_PA or near.endswith("འི"):
            return
        elif (word != "བར" or a in _VERBS_AFTER_BAR) and not _begins_noun(word, a, b):
            yield PA, near, "པ" if word in _BA else "བ"


def _begins_noun(word: str, a: str, b: str) -> bool:
    nouns = _NOUNS.get(word, frozenset())
    return a.removesuffix("འི") in nouns or f"{a}་{b.removesuffix('འི')}" in nouns


def _is_wish(a: str, b: str, c: str) -> bool:
    return (a in ("མཛོད", "ཤོག") and b == SHAD) or (a, b, c) == ("གྱུར", "ཅིག", SHAD)


def neighbour_rules(words: Sequence[str], i: int) -> list[tuple[str, str]]:
    """The rules that `words[i]` does not follow, and what each asks for."""
    word = words[i]
    if word in (_AFTER_G_D, _AFTER_OTHERS):
        right = _quote(words, i)
        return [(QUOTE, right)] if right not in (None, word) else []
    if word == "ཤིང":  # which is also wood, a tree
        return []
    found = []
    known = set()
    for rule, key, form in looks_at(words, i):
        right = neighbours().get((rule, key))
        if right is None or rule in known:
            continue
        known.add(rule)
        if right == form:
            continue
        if rule == CASE:
            if right == "གི":  # a row that only says that the genitive may stay
                continue
            right = AGENTIVE[word]
        elif rule == AGENT:
            right = ATTACHED[word]
        elif rule == PA:
            right = (_BA if word in _BA else _PA)[word]
        elif rule == WISH:
            right = f"{word}ར"
        found.append((rule, right))
    return found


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
