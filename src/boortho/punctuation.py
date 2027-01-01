"""The punctuation pass: shads, tshegs, spaces and, when asked, line breaks.

Modern editions agree on most of it, and a large corpus shows where (docs/adr/0014):

- one sign for the tsheg and one for the shad. ༑ and ༎ only tell how the lines of a
  pecha are filled;
- no tsheg before a shad, except after ང (ང་།);
- a space after one shad, and between two (། །), but none after the second;
- a final ཀ or ག takes the place of the first shad: བདག །, and བདག alone for one shad.
  With a vowel sign (གི, གོ) both ways are common, and the text is left as it is, unless
  `ga_with_vowels` asks for the same as after བདག;
- each line of a verse ends the same way. So where the lines around it end with ། །, one
  that ends with ག has ` །`, which is the mark that is most often forgotten;
- ༄༅། ། opens a text. In the middle of a sentence it is the head mark of a folio.

- two shads (། །) are for verse and for the end of a title, a chapter or a text. At the end
  of a sentence inside prose there is one.

What a text means is not touched: ༔ in treasure texts, ༈, and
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
from dataclasses import dataclass, replace
from functools import partial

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
_GA_VOWEL = "ག[ིེོུ]"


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
GA_VOWEL = PunctuationRule(
    "PUN-GA-VOWEL",
    APPLIED,
    "འདི་ཡི་གི། དེ།",
    "འདི་ཡི་གི དེ།",
    "a final གི, གུ, གེ or གོ takes the place of the first shad, as ག does",
    "Only with `ga_with_vowels`: editions are divided.",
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
PROSE_SHAD = PunctuationRule(
    "PUN-PROSE-SHAD",
    SUGGESTED,
    "བཀྲ་ཤིས་པ་དང་། །བདེ་ལེགས།",
    "བཀྲ་ཤིས་པ་དང་། བདེ་ལེགས།",
    "in prose, one shad is enough inside a sentence",
    "Two shads here are often a short or uneven verse, so a reader decides.",
)
SENTENCE_SHAD = PunctuationRule(
    "PUN-SENTENCE-SHAD",
    APPLIED,
    "བཀྲ་ཤིས་སོ། །བདེ་ལེགས།",
    "བཀྲ་ཤིས་སོ། བདེ་ལེགས།",
    "in prose, one shad is enough at the end of a sentence (སོ, ངོ, འོ...)",
    "Not in verse, nor at the end of a title, a chapter or a text. Some editions keep two.",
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
    GA_VOWEL,
    VERSE_GA,
    VERSE_SHAD,
    PROSE_SHAD,
    SENTENCE_SHAD,
    END_GA,
    BREAK,
)


def punctuation_rounds(
    layout: str = KEEP,
    disabled: Collection[str] = frozenset(),
    ga_with_vowels: bool = False,
) -> list[Round]:
    """The rules, in the order they run. Each reads what the one before it wrote.

    `ga_with_vowels`: གི, གུ, གེ and གོ take the place of a shad too."""
    if layout not in LAYOUTS:
        raise ValueError(f"unknown layout {layout!r}; choose from {', '.join(LAYOUTS)}")
    ends = _GA_OR_VOWEL if ga_with_vowels else _GA_ONLY
    rounds: list[tuple[PunctuationRule, Round]] = [
        (rule, _each(rule, pattern, change)) for rule, pattern, change in _PATTERNS
    ]
    if ga_with_vowels:
        rounds.append((GA_VOWEL, _each(GA_VOWEL, _GA_VOWEL_SHAD, _without_first_shad)))
    rounds += [
        (VERSE_GA, partial(_verse_ga, ends=ends)),
        (VERSE_SHAD, partial(_verse_shads, ends=ends)),
        (PROSE_SHAD, partial(_prose_shads, sentence=False, ends=ends)),
        (SENTENCE_SHAD, partial(_prose_shads, sentence=True, ends=ends)),
        (END_GA, _each(END_GA, ends.before_end, lambda m: m[1] + " ། །།")),
    ]
    if layout != KEEP:
        rounds.insert(0, (JOIN, _each(JOIN, _LINE_BREAK, _joined(layout, ends))))
    if layout == MODERN:
        rounds.append((BREAK, partial(_breaks, ends=ends)))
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


def _joined(layout: str, ends: _Ends) -> _Change:
    def join(m: re.Match[str]) -> str:
        last = m[0][0]
        if last in _TSHEG:
            return last
        if layout == MODERN and re.match(f"[{_LETTER}]", last):
            if not ends.drops(m.string, m.start() + 1):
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

_GA_VOWEL_SHAD = (
    rf"({_GA_VOWEL})།([{_SPACE}]?།)?(?![{_SPACE}]*།)(?=([{_LETTER}])?)"
)


class _Ends:
    """The endings that take the place of a shad, and the patterns that need them.

    After one of them, a space or the end of the line is one shad, and ` །` is two."""

    def __init__(self, *endings: str) -> None:
        behind = "|".join(f"(?<={ending})" for ending in endings)
        self._behind = re.compile(behind)
        self.marks = re.compile(rf"[་༌]?\s*[།༔](?:\s*[།༔])*|(?:{behind})(?=\s|\Z)")
        self.two_shads = re.compile(
            f"།[{_SPACE}]*།[{_SPACE}]*|(?:{behind})[{_SPACE}]+།[{_SPACE}]*"
        )
        # ག and two shads, at the end of a text: nothing follows, or another opens.
        last = "|".join(ending for ending in endings if ending != "ཀ")
        self.before_end = rf"({last}) །།(?=\s*(?:\Z|[{_HEAD}༈]))"

    def drops(self, text: str, at: int) -> bool:
        """Whether one of them ends at `at`."""
        return self._behind.match(text, at) is not None


_GA_ONLY = _Ends("ཀ", "ག")
_GA_OR_VOWEL = _Ends("ཀ", "ག", _GA_VOWEL)


@dataclass(frozen=True)
class Clause:
    """What is between two marks, and the marks: `text[line.end:stop]`."""

    line: Line
    stop: int
    shads: int  # with the one that ག took the place of
    terma: bool  # ༔
    drops: bool  # ends with ཀ or ག, which take the place of a shad
    opens: bool  # has ༄༅ or ༈ before it
    title: bool  # ends with བཞུགས་སོ
    language: bool  # རྒྱ་གར་སྐད་དུ, before the title in Sanskrit
    tibetan: bool

    def has_length(self, length: int) -> bool:
        return self.line.off(length) == 0


def clauses(text: str, ends: _Ends = _GA_ONLY) -> list[Clause]:
    """The clauses of `text`, in text order."""
    found, start = [], 0
    for m in ends.marks.finditer(text):
        line = line_of(text, start, m.start())
        if line is None:
            continue
        drops = ends.drops(text, m.start())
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


def _verse_ga(text: str, ends: _Ends = _GA_ONLY) -> list[Proposal]:
    """Repeated until nothing changes: where several lines in a row end with ག, the first
    one that gets its shad is what tells the next."""
    found, marked = clauses(text, ends), set()
    changed = True
    while changed:
        changed = False
        for i, clause in enumerate(found):
            if not clause.drops or clause.shads != 1:
                continue
            near = _around(found, i)
            doubles = [away for away, other in near if other.shads == 2]
            if len(doubles) >= 2 and 1 in doubles:
                found[i] = replace(clause, shads=2)
                marked.add(clause.line.end)
                changed = True
    return [
        _mark(VERSE_GA, text, at - 1, text[at - 1] + " །") for at in sorted(marked)
    ]


def _verse_shads(text: str, ends: _Ends = _GA_ONLY) -> list[Proposal]:
    found, proposals = clauses(text, ends), []
    for i, clause in enumerate(found):
        if clause.drops or clause.shads != 1:
            continue
        near = _around(found, i)
        if len(near) >= 3 and all(other.shads == 2 for _, other in near):
            proposals.append(_mark(VERSE_SHAD, text, clause.stop - 1, "། །"))
    return proposals


_CLOSING = re.compile("དགེའོ|མངྒ|མངྒ་ལཾ|སརྦ|ཤུབྷཾ|ཤུ")  # the good wishes after a text


def _ends_sentence(words: Sequence[str]) -> bool:
    """Whether the last word is the final particle: སོ after ས, but not the མོ of ཕག་མོ."""
    last = words[-1]
    if last.endswith("འོ"):
        return True
    if len(words) < 2 or len(last) != 2 or last[1] != "ོ":
        return False
    return last == "ཏོ" or words[-2].endswith(last[0])


def _ends_text(words: Sequence[str], following: str) -> bool:
    """Whether a chapter or a text ends here."""
    if words[-1] == "དགེའོ" or words[-2:] == ["རྫོགས", "སོ"]:
        return True
    if _CLOSING.fullmatch(following):
        return True
    return words[-1].endswith("འོ") and any(w.startswith("ལེའུ") for w in words)


def _prose_shads(
    text: str, sentence: bool, ends: _Ends = _GA_ONLY
) -> list[Proposal]:
    """One shad for two in prose, at the end of sentences or elsewhere."""
    found, proposals = clauses(text, ends), []
    lines = verse(found)
    for i, (clause, after) in enumerate(zip(found, found[1:])):
        if i in lines or clause.shads != 2 or clause.terma or not clause.tibetan:
            continue
        if clause.opens or clause.title or after.opens:
            continue
        words = [text[a:b] for a, b in clause.line.syllables]
        if _ends_text(words, text[slice(*after.line.syllables[0])]):
            continue
        # A verse too short or too uneven to be sure of.
        if {i - 1, i + 1} & lines and len(clause.line) <= 15:
            continue
        if any(other.shads == 2 for _, other in _around(found, i)):
            continue
        if _ends_sentence(words) != sentence:
            continue
        m = ends.two_shads.search(text, clause.line.end)
        if m is None or m.start() > clause.line.end + 1:
            continue
        if re.match(r"\r?\n\s*\n", text[m.end() :]):
            continue  # the end of a section
        mark = "།" if m[0][0] == "།" else ""
        space = "" if text[m.end() : m.end() + 1] in ("\r", "\n") else " "
        rule = SENTENCE_SHAD if sentence else PROSE_SHAD
        proposals.append(
            Proposal(m.start(), m.end(), m[0], mark + space, rule.status, rule.ref)
        )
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


def _breaks(text: str, ends: _Ends = _GA_ONLY) -> list[Proposal]:
    found = clauses(text, ends)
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
