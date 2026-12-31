"""Write `src/boortho/data/neighbours.tsv`: the form of a particle beside a word.

Usage, on a machine with some processors::

    pip install pyewts pyarrow
    python scripts/build_neighbours.py verbinator.xml CORPUS
    python scripts/build_neighbours.py verbinator.xml CORPUS --check samples.json

The arguments are those of `build_verb_forms.py`. What is counted is what
`boortho.neighbours.looks_at` reads, so the table and the rules cannot disagree. A
word gets a row when the corpus nearly always has the same form beside it.

`--check` writes no table. It makes one from half of the texts, says how often the
other half departs from it, and writes some of these places to a file, to be read.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from functools import partial
from multiprocessing import Pool
from pathlib import Path

from build_verb_forms import Lexicon, texts

from boortho import neighbours as rules
from boortho.canonical import canonicalize
from boortho.grammar import syllables_and_shads

TARGET = Path(__file__).parents[1] / "src/boortho/data/neighbours.tsv"
# rule -> times a form must be seen, and how many times more than the others
NEEDED = {
    rules.ZHING: (30, 30),
    rules.CASE: (30, 20),
    rules.AGENT: (30, 20),
    rules.PA: (50, 50),
    rules.WISH: (20, 20),
}
# The forms that a rule may ask for. The others are left to the particle pass.
RIGHT = {
    rules.ZHING: ("ཅིང", "ཤིང"),
    rules.CASE: ("གིས",),
    rules.AGENT: ("ས",),
    rules.PA: ("པ", "བ"),
    rules.WISH: ("པར",),
}
# Verbs that are as often the end of a noun: ཚོགས་ཞིང, སངས་རྒྱས་ཞིང.
REALMS = frozenset(
    "ཚོགས རྒྱས དག ལས ས སྤྱོད གནས སེམས འབྱམས མེད གཤེགས ཕྱུག སྒྲུབ སྨད ལྡན ལུས ཆོས གཡས སོགས ཆུབ མཇེད སྟོད "
    "བཅས གྲུབ ཁྱབ ཞིག ཚངས ཤེས རྫོགས འོད རིགས སྐྱེས ཕྱག".split()
)
# Verbs that are also nouns, or that need no agent: a genitive may well come before.
NO_AGENT = frozenset(
    "གསུངས མཆོད ཐོས སྟོན གནས འབྱུང བཞུགས གནང མཛད གཤེགས བརྩམས འདུ འཆར བྱོན ཚོར".split()
)
# Verbs that are often the start of a noun (གསོལ་བ, མཐོང་བྱེད): they get no row alone.
NOT_ALONE = NO_AGENT | frozenset(
    "གསོལ བསྟན བརླབས བརླབ མཐོང བཟོད ཞུས བྲིས བསྒྱུར བཅིངས བསྟེན བླང བསླད བགྱིས བྲབ སྲུངས བསྒྲུབས "
    "བཀུར བརྙས བསྟོད སུ".split()
)
# The same where the genitive is attached: པའི་བསྟན is often པའི་བསྟན་པ, cut short.
NO_AGENT_ATTACHED = NO_AGENT | frozenset(
    "མཛད འགྲོ གསུང བཤད བསྟན སུ བསྡུས སྨྲས ཞུས བསམས ཅིར ཁྱེད ཁོང རེ གོམ བསྟེན ཤེས".split()
)
# བཀྲ་ཤིས་པ་ཤོག, གཡང་ཆགས་པ་ཤོག and རོལ་པ་མཛོད are right.
GOOD_WISHES = frozenset("ཤིས ཆགས རོལ".split())

# For a row about a verb whatever comes after it: the times it must have the agentive,
# and how many times more than the genitive. The words after it that have the genitive
# in more than this share of at least so many places are left out, and get a row that
# says so: ཟིན་བྲིས, notes.
VERB_NEEDED = (100, 20)
EXCEPTION_SHARE, EXCEPTION_SEEN = 0.15, 3

Counts = Counter[tuple[str, str, str]]
Verbs = Counter[str]  # form -> more than 0 if the verb has an agent


def count(item: tuple[int, str]) -> tuple[int, Counts]:
    words = [w for w, _, _ in syllables_and_shads(canonicalize(item[1]))]
    return item[0], Counter(x for i in range(len(words)) for x in rules.looks_at(words, i))


def allowed(rule: str, key: str, verbs: Verbs) -> bool:
    if rule == rules.ZHING:
        return key in verbs and key not in REALMS
    if rule == rules.CASE:
        verb = key.split("་")[0]
        return verb in verbs and verb not in NO_AGENT
    if rule == rules.AGENT:
        verb = key.split("་")[0]
        return verbs[verb] > 0 and verb not in NO_AGENT_ATTACHED
    if rule == rules.WISH:
        return key not in GOOD_WISHES
    return True


def table(counts: Counts, verbs: Verbs) -> dict[tuple[str, str], tuple[str, int, int]]:
    """(rule, word) -> the right form, the times it is not there, the times it is."""
    forms: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    for (rule, key, form), times in counts.items():
        forms[rule, key][form] += times
    rows = {}
    for (rule, key), found in forms.items():
        best, times = max(found.items(), key=lambda x: x[1])
        others = found.total() - times
        seen, ratio = NEEDED[rule]
        if best not in RIGHT[rule] or not allowed(rule, key, verbs):
            continue
        if times >= max(seen, ratio * others) and (rule != rules.CASE or "་" in key):
            rows[rule, key] = best, others, times
    return rows | verb_rows(forms, verbs)


def verb_rows(
    forms: dict[tuple[str, str], Counter[str]], verbs: Verbs
) -> dict[tuple[str, str], tuple[str, int, int]]:
    """The rows about the case before a verb, whatever comes after it."""
    after: dict[str, dict[str, Counter[str]]] = defaultdict(dict)
    for (rule, key), found in forms.items():
        if rule == rules.CASE and "་" in key:
            after[key.split("་")[0]][key] = found
    rows = {}
    for verb, pairs in after.items():
        if verbs[verb] <= 0 or verb in NOT_ALONE:
            continue
        stays = {
            key: found
            for key, found in pairs.items()
            if found["གི"] >= EXCEPTION_SEEN
            and found["གི"] >= EXCEPTION_SHARE * found.total()
        }
        rest = sum((found for key, found in pairs.items() if key not in stays), Counter())
        seen, ratio = VERB_NEEDED
        if rest["གིས"] >= max(seen, ratio * rest["གི"]):
            rows[rules.CASE, verb] = "གིས", rest["གི"], rest["གིས"]
            for key, found in stays.items():
                rows[rules.CASE, key] = "གི", found["གིས"], found["གི"]
    return rows


def check(
    rows: dict[tuple[str, str], str], item: tuple[int, str]
) -> tuple[Counter[tuple[str, bool]], list[tuple[str, str]]]:
    """How often a text of the other half follows the rows, and where it does not."""
    follows: Counter[tuple[str, bool]] = Counter()
    departs: list[tuple[str, str]] = []
    if item[0] % 2 == 0:
        return follows, departs
    words = [w for w, _, _ in syllables_and_shads(canonicalize(item[1]))]
    rules.neighbours = lambda: rows  # type: ignore[assignment]
    for i, word in enumerate(words):
        wrong = rules.neighbour_rules(words, i)
        for rule, right in wrong:
            left, rest = "་".join(words[max(0, i - 9) : i]), "་".join(words[i + 1 : i + 8])
            departs.append((rule, f"{left}【{word} > {right}】{rest}"))
            follows[rule, False] += 1
        if wrong:
            continue
        if word in ("ཅེས", "ཞེས") and rules._quote(words, i) == word:
            follows[rules.QUOTE, True] += 1
        known = set()
        for rule, key, form in rules.looks_at(words, i):
            if (rule, key) in rows and rule not in known:
                known.add(rule)
                follows[rule, True] += rows[rule, key] == form != "གི"
    return follows, departs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("verbinator")
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--check", type=Path, metavar="SAMPLES")
    parser.add_argument("-j", "--processes", type=int, default=8)
    parser.add_argument("-o", "--output", type=Path, default=TARGET)
    args = parser.parse_args()
    verbs = Lexicon(args.verbinator).agent
    halves: tuple[Counts, Counts] = Counter(), Counter()
    with Pool(args.processes) as pool:
        for i, found in pool.imap_unordered(count, texts(args.corpus)):
            halves[i % 2].update(found)
    if args.check is None:
        write(table(halves[0] + halves[1], verbs), args.output)
        return
    rows = {key: right for key, (right, *_) in table(halves[0], verbs).items()}
    follows: Counter[tuple[str, bool]] = Counter()
    samples = defaultdict(list)
    with Pool(args.processes) as pool:
        job = partial(check, rows)
        for some, departs in pool.imap_unordered(job, texts(args.corpus)):
            follows.update(some)
            for rule, context in departs:
                samples[rule].append(context)
    print("rule\tdeparts\tfollows\tshare")
    for rule in (*NEEDED, rules.QUOTE):
        no, yes = follows[rule, False], follows[rule, True]
        print(f"{rule}\t{no}\t{yes}\t{no / max(1, no + yes):.2%}")
    random.seed(1)
    some_places = {r: random.sample(x, min(40, len(x))) for r, x in samples.items()}
    args.check.write_text(json.dumps(some_places, ensure_ascii=False, indent=1), "utf-8")


def write(rows: dict[tuple[str, str], tuple[str, int, int]], output: Path) -> None:
    lines = [
        "# The form that a particle nearly always has beside a word.",
        "# Made by scripts/build_neighbours.py from BoCorpus.",
        "# rule\tthe word\tright form\ttimes the corpus has another one, and this one",
    ]
    for (rule, key), (right, others, times) in sorted(rows.items()):
        lines.append(f"{rule}\t{key}\t{right}\t{others}\t{times}")
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(Counter(rule for rule, _ in rows))


if __name__ == "__main__":
    main()
