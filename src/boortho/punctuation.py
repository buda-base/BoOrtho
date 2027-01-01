"""The punctuation pass: shads, tshegs, spaces and, when asked, line breaks.

Modern editions agree on most of it, and a large corpus shows where (docs/adr/0014):

- one sign for the tsheg and one for the shad. ༑ and ༎ only tell how the lines of a
  pecha are filled;
- no tsheg before a shad, except after ང (ང་།);
- a space after one shad, and between two (། །), but none after the second;
- a final ཀ or ག takes the place of the first shad: བདག །, and བདག alone for one shad.
  With a vowel sign (གི, གོ) both ways are common, and the text is left as it is;
- each line of a verse ends the same way. So where the lines around it end with ། །, one
  that ends with ག has ` །`, which is the mark that is most often forgotten;
- ༄༅། ། opens a text. In the middle of a sentence it is the head mark of a folio.

What a text means is not touched: one shad or two in prose, ༔ in treasure texts, ༈, and
།། །། at the end of a section stay as they are.

`layout` says what to do with line breaks:

    KEEP        nothing (the default)
    CONTINUOUS  join the lines, as on a pecha. An empty line still separates two texts
    MODERN      join them, then start a new line for each line of verse, each text and
                each section. Prose stays one paragraph.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass

from boortho.changelog import APPLIED, SUGGESTED, RuleRef
from boortho.metre import LONGEST, SHORTEST, Line, line_of
from boortho.passes import Proposal, Round
from boortho.protect import NOT_TIBETAN

KEEP = "keep"
CONTINUOUS = "continuous"
MODERN = "modern"
LAYOUTS = (KEEP, CONTINUOUS, MODERN)

_LETTER = "\u0f00\u0f39\u0f40-\u0f6c\u0f71-\u0f84\u0f8d-\u0fbc"
_VOWEL = "\u0f71-\u0f7e\u0f80-\u0f84"
_SPACE = " \u00a0"
_TSHEG = "་༌"
_HEAD = "༄༅༆"


@dataclass(frozen=True)
class PunctuationRule:
    """One rule of the pass. `source` and `target` are an example."""

    id: str
    status: str
    source: str
    target: str
    description: str
    note: str = ""

    @property
    def ref(self) -> RuleRef:
        return RuleRef("punctuation", self.id)


JOIN = PunctuationRule(
    "PUN-JOIN",
    APPLIED,
    "བཀྲ་\nཤིས།",
    "བཀྲ་ཤིས།",
    "a line that ends inside a sentence is joined to the next",
    "Only with layout continuous or modern.",
)
FOLIO = PunctuationRule(
    "PUN-FOLIO",
    APPLIED,
    "བཀྲ་༄༅། །ཤིས།",
    "བཀྲ་ཤིས།",
    "༄༅། ། after a tsheg is the head mark of a folio, not the start of a text",
)
SIGN = PunctuationRule(
    "PUN-SIGN",
    APPLIED,
    "བཀྲ་ཤིས༑",
    "བཀྲ་ཤིས།",
    "the forms of the shad that pechas use (༑ ༎ ༏ ༐) are written །",
)
TSHEG = PunctuationRule(
    "PUN-TSHEG",
    APPLIED,
    "བཀྲ་་ཤིས།",
    "བཀྲ་ཤིས།",
    "a double tsheg, or a non-breaking one (༌), is written ་",
    "Three or more stand for words left out, and are kept.",
)
TSHEG_SHAD = PunctuationRule(
    "PUN-TSHEG-SHAD",
    APPLIED,
    "བཀྲ་ཤིས་།",
    "བཀྲ་ཤིས།",
    "no tsheg before a shad, except after ང",
)
NGA = PunctuationRule(
    "PUN-NGA",
    APPLIED,
    "དང།",
    "དང་།",
    "a tsheg between ང and a shad, so that it is not read as ད",
)
VISARGA = PunctuationRule(
    "PUN-VISARGA",
    APPLIED,
    "ཨཱཿ་ཧཱུྃ།",
    "ཨཱཿཧཱུྃ།",
    "no tsheg after a visarga",
)
SPACE = PunctuationRule(
    "PUN-SPACE",
    APPLIED,
    "བཀྲ་ཤིས །།བདེ་ལེགས།",
    "བཀྲ་ཤིས། །བདེ་ལེགས།",
    "one space after a shad and between two, none before the first or after the second",
)
GA = PunctuationRule(
    "PUN-GA",
    APPLIED,
    "བདག། །",
    "བདག །",
    "a final ཀ or ག without a vowel sign takes the place of the first shad",
)
VERSE_GA = PunctuationRule(
    "PUN-VERSE-GA",
    APPLIED,
    "ཐོབ་པར་ཤོག",
    "ཐོབ་པར་ཤོག །",
    "a line of verse that ends with ག has ` །` where the lines around it end with ། །",
)
VERSE_SHAD = PunctuationRule(
    "PUN-VERSE-SHAD",
    SUGGESTED,
    "གསལ།",
    "གསལ། །",
    "a line of verse has two shads where the four lines around it, or three, have them",
    "Prose can also have clauses of the same length, so a reader decides.",
)
END_GA = PunctuationRule(
    "PUN-END-GA",
    SUGGESTED,
    "གྱུར་ཅིག །།",
    "གྱུར་ཅིག ། །།",
    "at the end of a text, ག takes the place of one of the four shads of །། །།",
)
BREAK = PunctuationRule(
    "PUN-BREAK",
    APPLIED,
    "བཞུགས་སོ། །ན་མོ།",
    "བཞུགས་སོ། །\nན་མོ།",
    "a new line for each line of verse, each text and each section",
    "Only with layout modern.",
)
PUNCTUATION_RULES = (
    JOIN,
    FOLIO,
    SIGN,
    TSHEG,
    TSHEG_SHAD,
    NGA,
    VISARGA,
    SPACE,
    GA,
    VERSE_GA,
    VERSE_SHAD,
    END_GA,
    BREAK,
)


def punctuation_rounds(
    layout: str = KEEP, disabled: Collection[str] = frozenset()
) -> list[Round]:
    """The rules, in the order they run. Each reads what the one before it wrote."""
    if layout not in LAYOUTS:
        raise ValueError(f"unknown layout {layout!r}; choose from {', '.join(LAYOUTS)}")
    rounds: list[tuple[PunctuationRule, Round]] = [
        (rule, _each(rule, pattern, change)) for rule, pattern, change in _PATTERNS
    ]
    rounds += [(VERSE_GA, _verse_ga), (VERSE_SHAD, _verse_shads), _END_GA_ROUND]
    if layout != KEEP:
        rounds.insert(0, (JOIN, _each(JOIN, _LINE_BREAK, _joined(layout))))
    if layout == MODERN:
        rounds.append((BREAK, _breaks))
    return [run for rule, run in rounds if rule.id not in disabled]


_Change = Callable[["re.Match[str]"], str]


def _each(rule: PunctuationRule, pattern: str, change: _Change) -> Round:
    """A round that rewrites every match of `pattern` that `change` changes."""
    compiled = re.compile(pattern)

    def run(text: str) -> list[Proposal]:
        return [
            Proposal(m.start(), m.end(), m[0], target, rule.status, rule.ref)
            for m in compiled.finditer(text)
            if (target := change(m)) != m[0]
        ]

    return run


# A single line break, with what is before it. An empty line is left alone.
_LINE_BREAK = (
    rf"[^\s][{_SPACE}]*(?<![\r\n])(?:\r?\n)(?![{_SPACE}]*[\r\n]|[{_SPACE}]*\Z)[{_SPACE}]*"
)


def _joined(layout: str) -> _Change:
    def join(m: re.Match[str]) -> str:
        last = m[0][0]
        if last in _TSHEG:
            return last
        if layout == MODERN and re.match(f"[{_LETTER}]", last) and last not in "ཀག":
            return m[0]  # a title without a shad
        return last + " "

    return join


def _signs(m: re.Match[str]) -> str:
    return "།།" if m[0] == "༎" else "།"


def _before_shad(m: re.Match[str]) -> str:
    return m[0] if re.search(f"ང[{_VOWEL}]*$", m[1]) else m[1]


def _spaced(m: re.Match[str]) -> str:
    """The marks between two words, with their spaces as they should be."""
    last, between, after = m[1], m[2], m[3]
    marks = re.sub(f"[{_SPACE}]", "", between)
    letter = bool(after) and re.match(f"[{_LETTER}]", after)
    if not marks:
        return last if last in _TSHEG and letter else last + " "
    # After ཀ, ག and ཤ, even with a vowel sign, the first shad may have been dropped.
    # Not where both are written: གི ། ། is གི། །.
    both = re.fullmatch(f"[{_SPACE}]*།[{_SPACE}]+།[{_SPACE}]*", between)
    dropped = between[0] in _SPACE and last[0] in "ཀགཤ" and not both
    if set(marks) != {"།"}:
        inside = re.sub(f"[{_SPACE}]+", " ", between.strip(_SPACE))
    else:
        inside = {2: "།།" if dropped else "། །", 4: "།། །།"}.get(
            len(marks), re.sub(f"[{_SPACE}]+", " ", between.strip(_SPACE))
        )
    if letter:
        space = " " if len(marks) == 1 and not dropped else ""
    else:
        space = " " if after and between[-1] in _SPACE else ""
    return last + (" " if dropped else "") + inside + space


def _without_first_shad(m: re.Match[str]) -> str:
    if m[2]:
        return m[1] + " །"
    return m[1] + (" " if m[3] else "")


_PATTERNS: tuple[tuple[PunctuationRule, str, _Change], ...] = (
    (
        FOLIO,
        rf"(?<=[{_TSHEG}])([{_SPACE}]*(?:\r?\n)?[{_SPACE}]*)[{_HEAD}]+(?:[{_SPACE}]*[།༎༑])*[{_SPACE}]*(?=[{_LETTER}])",
        lambda m: "\n" if "\n" in m[1] else "",
    ),
    (SIGN, "[༎༏༐༑]", _signs),
    (TSHEG, rf"(?<![{_TSHEG}])(?:[{_TSHEG}]{{2}}|༌)(?![{_TSHEG}])", lambda m: "་"),
    (
        TSHEG_SHAD,
        rf"([{_LETTER}]+)[{_TSHEG}][{_SPACE}]*(?=[།༔])",
        _before_shad,
    ),
    (NGA, rf"ང[{_VOWEL}]*(?=[{_SPACE}]*།)", lambda m: m[0] + "་"),
    (VISARGA, rf"ཿ[{_TSHEG}](?=[{_SPACE}]*[{_LETTER}])", lambda m: "ཿ"),
    (
        SPACE,
        rf"([{_TSHEG}]|[{_LETTER}][{_VOWEL}]*)"
        rf"([{_SPACE}]*[།༔](?:[{_SPACE}]*[།༔])*[{_SPACE}]*(?![{_SPACE}\r\n])"
        rf"|[{_SPACE}]*[།༔](?:[{_SPACE}]*[།༔])*"
        rf"|[{_SPACE}]+(?![{_SPACE}\r\n]))(?=([^\r\n])?)",
        _spaced,
    ),
    (
        GA,
        rf"([ཀག])།([{_SPACE}]?།)?(?![{_SPACE}]*།)(?=([{_LETTER}])?)",
        _without_first_shad,
    ),
)

# ག and two shads, at the end of a text: nothing follows, or the opening of another.
_END_GA_ROUND = (
    END_GA,
    _each(END_GA, rf"ག །།(?=\s*(?:\Z|[{_HEAD}༈]))", lambda m: "ག ། །།"),
)


@dataclass(frozen=True)
class Clause:
    """What is between two marks, and the marks: `text[line.end:stop]`."""

    line: Line
    stop: int
    shads: int  # with the one that ག took the place of
    terma: bool  # ༔
    drops: bool  # ends with ཀ or ག
    opens: bool  # has ༄༅ or ༈ before it
    title: bool  # ends with བཞུགས་སོ
    language: bool  # རྒྱ་གར་སྐད་དུ, before the title in Sanskrit
    tibetan: bool

    def has_length(self, length: int) -> bool:
        return self.line.off(length) == 0


_MARKS = re.compile(r"[་༌]?\s*[།༔](?:\s*[།༔])*|(?<=[ཀག])(?=\s|\Z)")


def clauses(text: str) -> list[Clause]:
    """The clauses of `text`, in text order."""
    found, start = [], 0
    for m in _MARKS.finditer(text):
        line = line_of(text, start, m.start())
        if line is None:
            continue
        drops = text[m.start() - 1] in "ཀག"
        # གི །: the shad was dropped after a vowel sign too.
        taken = drops or re.search(f"[ཀགཤ][{_VOWEL}]*[{_SPACE}]+།$", text[start : m.end()])
        words = [text[a:b] for a, b in line.syllables]
        foreign = sum(NOT_TIBETAN.search(word) is not None for word in words)
        found.append(
            Clause(
                line,
                m.end(),
                m[0].count("།") + bool(taken),
                "༔" in m[0],
                drops,
                re.search(f"[{_HEAD}༈]", text[start : line.syllables[0][0]])
                is not None,
                words[-2:] == ["བཞུགས", "སོ"],
                words[-2:] == ["སྐད", "དུ"],
                foreign * 3 < len(words),
            )
        )
        start = m.end()
    return found


def _around(found: Sequence[Clause], i: int) -> list[tuple[int, Clause]]:
    """The two clauses before clause i and the two after it that have its length, with
    how far they are. None where it cannot be a line of verse."""
    length = len(found[i].line)
    if not SHORTEST <= length <= LONGEST or found[i].terma:
        return []
    return [
        (abs(i - j), found[j])
        for j in (i - 2, i - 1, i + 1, i + 2)
        if 0 <= j < len(found) and found[j].has_length(length) and not found[j].terma
    ]


def _verse_ga(text: str) -> list[Proposal]:
    found, proposals = clauses(text), []
    for i, clause in enumerate(found):
        if not clause.drops or clause.shads != 1:
            continue
        near = _around(found, i)
        doubles = [away for away, other in near if other.shads == 2]
        if len(doubles) >= 2 and 1 in doubles:
            at = clause.line.end
            proposals.append(_mark(VERSE_GA, text, at - 1, text[at - 1] + " །"))
    return proposals


def _verse_shads(text: str) -> list[Proposal]:
    found, proposals = clauses(text), []
    for i, clause in enumerate(found):
        if clause.drops or clause.shads != 1:
            continue
        near = _around(found, i)
        if len(near) >= 3 and all(other.shads == 2 for _, other in near):
            proposals.append(_mark(VERSE_SHAD, text, clause.stop - 1, "། །"))
    return proposals


def _mark(rule: PunctuationRule, text: str, start: int, target: str) -> Proposal:
    """A proposal for the character at `start`, and for the space after it when a word
    follows: the second shad of a pair has none."""
    end = start + 1
    if re.match(rf"[{_SPACE}]+[{_LETTER}]", text[end : end + 8]):
        end = re.compile(f"[{_SPACE}]+").match(text, end).end()  # type: ignore[union-attr]
    return Proposal(start, end, text[start:end], target, rule.status, rule.ref)


VERSE = 4  # lines of the same length that make a verse


def verse(found: Sequence[Clause]) -> set[int]:
    """Which clauses are lines of verse: `VERSE` or more of the same length in a row, and
    what stands between two of them (a refrain, the line that a mantra takes)."""
    lines: set[int] = set()
    for i, clause in enumerate(found):
        length = len(clause.line)
        if not SHORTEST <= length <= LONGEST or not clause.tibetan:
            continue
        j = i
        while j < len(found) and found[j].has_length(length) and found[j].tibetan:
            j += 1
        if j - i >= VERSE:
            lines.update(range(i, j))
    ordered = sorted(lines)
    for a, b in zip(ordered, ordered[1:]):
        if b - a == 2 and len(found[a + 1].line) <= LONGEST:
            lines.add(a + 1)
    return lines


def _breaks(text: str) -> list[Proposal]:
    found = clauses(text)
    lines = verse(found)
    proposals = []
    for i, (clause, after) in enumerate(zip(found, found[1:])):
        if not (
            i in lines
            or i + 1 in lines
            or after.opens
            or (clause.opens and not clause.language)
            or clause.title
            or clause.shads > 2
            or (clause.terma and len(clause.line) >= SHORTEST)
        ):
            continue
        end = clause.stop
        while text[end : end + 1] in (" ", "\u00a0"):
            end += 1
        if text[end : end + 1] in ("\r", "\n"):
            continue
        start = clause.stop - 1
        proposals.append(
            Proposal(
                start, end, text[start:end], text[start] + "\n", BREAK.status, BREAK.ref
            )
        )
    return proposals
