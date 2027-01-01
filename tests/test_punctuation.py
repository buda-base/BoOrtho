"""The punctuation pass: one rule at a time, then verse and line breaks."""

import re

import pytest

from boortho import DEFAULT_TYPES, SUGGESTED, fix_punctuation, normalize
from boortho.punctuation import PUNCTUATION_RULES, punctuation_rounds

VERSE = (
    "སངས་རྒྱས་ཆོས་དང་ཚོགས་ཀྱི་མཆོག་རྣམས་ལ། །བྱང་ཆུབ་བར་དུ་བདག་ནི་སྐྱབས་སུ་མཆི། །"
    "བདག་གིས་སྦྱིན་སོགས་བགྱིས་པའི་བསོད་ནམས་ཀྱིས། །འགྲོ་ལ་ཕན་ཕྱིར་སངས་རྒྱས་འགྲུབ་པར་ཤོག །"
)
LINES = re.sub("(?<= །)(?=.)", "\n", VERSE)


def fixed(text, layout="keep"):
    return fix_punctuation(text, layout=layout).text


def ids(text, layout="keep"):
    return [c.rule_id for c in fix_punctuation(text, layout=layout).change_log]


@pytest.mark.parametrize(
    "written, right, rule",
    [
        ("བཀྲ་ཤིས༑ བདེ་ལེགས།", "བཀྲ་ཤིས། བདེ་ལེགས།", "PUN-SIGN"),
        ("བཀྲ་་ཤིས།", "བཀྲ་ཤིས།", "PUN-TSHEG"),
        ("དང༌།", "དང་།", "PUN-TSHEG"),
        ("བཀྲ་ཤིས་།", "བཀྲ་ཤིས།", "PUN-TSHEG-SHAD"),
        ("དང།", "དང་།", "PUN-NGA"),
        ("ཆུང་ངུ།", "ཆུང་ངུ་།", "PUN-NGA"),
        ("ཨཱཿ་ཧཱུྃ།", "ཨཱཿཧཱུྃ།", "PUN-VISARGA"),
        ("བཀྲ་ཤིས །", "བཀྲ་ཤིས།", "PUN-SPACE"),
        ("བཀྲ་ཤིས།བདེ་ལེགས།", "བཀྲ་ཤིས། བདེ་ལེགས།", "PUN-SPACE"),
        ("བཀྲ་ཤིས།།", "བཀྲ་ཤིས། །", "PUN-SPACE"),
        ("བཀྲ་ཤིས། །  ༄༅། །ན།", "བཀྲ་ཤིས། ། ༄༅། །ན།", "PUN-SPACE"),
        ("བཀྲ་ཤིས༔བདེ་ལེགས༔", "བཀྲ་ཤིས༔ བདེ་ལེགས༔", "PUN-SPACE"),
        ("བཀྲ་ ཤིས།", "བཀྲ་ཤིས།", "PUN-SPACE"),
        ("བཀྲ་ཤིས།།།།", "བཀྲ་ཤིས།། །།", "PUN-SPACE"),
        ("བདག། །", "བདག །", "PUN-GA"),
        ("བཀྲ་ཤིས་སོ། །དེ་ནས།", "བཀྲ་ཤིས་སོ། དེ་ནས།", "PUN-SENTENCE-SHAD"),
        ("བདག། དེ།", "བདག དེ།", "PUN-GA"),
        ("བདག།", "བདག", "PUN-GA"),
        ("བརྟན་༄༅། །པར།", "བརྟན་པར།", "PUN-FOLIO"),
        ("བརྟན་\n༄༅། །པར།", "བརྟན་\nཔར།", "PUN-FOLIO"),
    ],
)
def test_each_rule(written, right, rule):
    assert fixed(written) == right
    assert ids(written) == [rule]
    assert fixed(right) == right


@pytest.mark.parametrize(
    "text",
    [
        "བཀྲ་ཤིས། བདེ་ལེགས། །དེ་དང་། །།",
        "བདག །དེ། བདག དེ།",  # ག has taken the place of the shad
        "འདི་ཡི་གི །དེ། འདི་ཡི་གི། །དེ།",  # with a vowel sign, both are written
        "རྡོ་རྗེ་ཕག་མོ།",
        "རྫོགས་སོ། །དེ་ནས།",  # two shads at the end of a text
        "བྱའོ། །དགེའོ། །དགེའོ། །",
        "ལེའུ་དང་པོའོ། །གཉིས་པ་ནི།",
        "ལྔ། རྟགས། བདུན།",  # not a ང that ends a syllable
        "བཀྲ་ཤིས༔ བདེ་ལེགས༔",
        "བཀྲ་་་ཤིས།",  # words left out
        "རྫོགས་སོ།། །།\n༄༅། །རྒྱ་གར་སྐད་དུ།",
        "རྫོགས་སོ། །༄༅། །རྒྱ་གར་སྐད་དུ།",  # opens a text
        "ལེའུ་དང་པོ་\n\n༄༅། །རྒྱ་གར་སྐད་དུ།",  # after an empty line too
        "༈ དེ་ནས།",
        "",
    ],
)
def test_what_is_right_is_left_alone(text):
    assert fixed(text) == text


@pytest.mark.parametrize("text", [VERSE, LINES])
def test_a_line_that_ends_with_ga_has_its_shad(text):
    assert ids(text) == []
    assert fixed(text.removesuffix(" །")) == text
    assert ids(text.removesuffix(" །")) == ["PUN-VERSE-GA"]


def test_ga_inside_a_verse_in_running_text():
    lines = VERSE.replace("རྣམས་ལ། །", "རྣམས་མིག ")
    assert fixed(lines) == lines.replace("མིག ", "མིག །")


def test_several_lines_in_a_row_that_end_with_ga():
    line = "གྲོང་པའི་བུ་མོ་གཉིས་ཀྱིས་"
    right = LINES + "\n" + "\n".join([line + "ཆུ་ལེན་ཅིག །"] * 3)
    text = right.replace("ཅིག །", "ཅིག")
    assert fixed(text) == right
    assert ids(text) == ["PUN-VERSE-GA"] * 3


@pytest.mark.parametrize(
    "written, right",
    [
        ("འདི་ཡི་གི། དེ།", "འདི་ཡི་གི དེ།"),
        ("འདི་ཡི་གི།དེ།", "འདི་ཡི་གི དེ།"),
        ("འདི་ཡི་གེ།", "འདི་ཡི་གེ"),
        ("བཀྲ་ཤིས་འགོ། །", "བཀྲ་ཤིས་འགོ །"),
        ("ཡི་གེའི། དེ།", "ཡི་གེའི། དེ།"),  # does not end with the vowel of ག
        ("སྒོ། དེ།", "སྒོ། དེ།"),
        ("བདག། དེ།", "བདག དེ།"),
    ],
)
def test_ga_with_a_vowel_sign_is_an_option(written, right):
    assert fix_punctuation(written, ga_with_vowels=True).text == right
    assert fix_punctuation(right, ga_with_vowels=True).text == right


@pytest.mark.parametrize("layout", ["keep", "continuous", "modern"])
def test_a_line_that_ends_with_ga_and_a_vowel_sign(layout):
    text = (LINES if layout != "continuous" else VERSE).replace("པར་ཤོག །", "པའི་འགོ །")
    missing = text.removesuffix(" །")
    assert "PUN-VERSE-GA" not in ids(missing, layout)
    assert fix_punctuation(missing, layout, ga_with_vowels=True).text == text
    assert fix_punctuation(text, layout, ga_with_vowels=True).text == text


def test_ga_is_left_alone_where_the_lines_have_one_shad():
    text = LINES.replace("། །", "།").removesuffix(" །")
    assert fixed(text) == text


def test_ga_is_left_alone_in_prose():
    text = "དེ་ནས་བདག་གིས་སྨྲས་པ། །འདི་ནི་བདག་གི་ཡིན་པར་ཤོག ཅེས་སོ། །"
    assert fixed(text) == text


def test_two_shads_inside_a_sentence_are_only_suggested():
    [change] = fix_punctuation("དེ་ནས་སྨྲས་པ། །འདི་ནི།").change_log
    assert (change.rule_id, change.status) == ("PUN-PROSE-SHAD", SUGGESTED)


def test_the_marks_under_a_name_do_not_hide_a_verse():
    text = LINES.replace("བདག་ནི", "བད༵ག་ནི༵")
    assert ids(text) == []


def test_a_missing_second_shad_is_only_suggested():
    text = VERSE.replace("མཆི། །", "མཆི། ") + VERSE
    [change] = fix_punctuation(text).change_log
    assert (change.rule_id, change.status) == ("PUN-VERSE-SHAD", SUGGESTED)
    assert change.target == "། །"


def test_the_shads_at_the_end_of_a_text_after_ga_are_only_suggested():
    [change] = fix_punctuation("དགེ་ལེགས་སུ་གྱུར་ཅིག །།\n༄༅། །ན་མོ།").change_log
    assert (change.rule_id, change.target) == ("PUN-END-GA", "ག ། །།")


PECHA = (
    "༄༅། །སྐྱབས་འགྲོ་བཞུགས་སོ། །དེ་ནས་སྐྱབས་སུ་འགྲོ་\nབ་ནི། " + VERSE[:60] + "\n"
    + VERSE[60:] + "ཞེས་ལན་གསུམ་\nབརྗོད་དོ།། །།༄༅། །གཞན་ཡང་།"
)


def test_continuous_joins_the_lines():
    assert "\n" not in fixed(PECHA, "continuous")
    assert fixed(LINES, "continuous") == VERSE


def test_modern_gives_each_line_of_verse_a_line():
    assert fixed(VERSE, "modern") == LINES == fixed(LINES, "modern")
    assert fixed(PECHA, "modern").split("\n") == [
        "༄༅། །སྐྱབས་འགྲོ་བཞུགས་སོ། །",
        "དེ་ནས་སྐྱབས་སུ་འགྲོ་བ་ནི།",
        *LINES.split("\n"),
        "ཞེས་ལན་གསུམ་བརྗོད་དོ།། །།",
        "༄༅། །གཞན་ཡང་།",
    ]


def test_modern_keeps_prose_together():
    text = "དེ་ནས་རྒྱལ་པོ་དེ་\nསོང་ངོ་། བློན་པོ་རྣམས་ཀྱིས་ཀྱང་རྗེས་སུ་\nའབྲངས་སོ། །"
    assert fixed(text, "modern") == text.replace("\n", "")


def test_modern_gives_each_line_of_a_treasure_text_a_line():
    text = "ཧཱུྃ༔ ཨོ་རྒྱན་ཡུལ་གྱི་ནུབ་བྱང་མཚམས༔ པདྨ་གེ་སར་སྡོང་པོ་ལ༔ "
    assert fixed(text, "modern").split("\n")[1:] == ["པདྨ་གེ་སར་སྡོང་པོ་ལ༔"]


@pytest.mark.parametrize("layout", ["continuous", "modern"])
def test_an_empty_line_stays(layout):
    assert fixed("བཀྲ་ཤིས།\n\nབདེ་ལེགས།", layout) == "བཀྲ་ཤིས།\n\nབདེ་ལེགས།"


@pytest.mark.parametrize("layout", ["keep", "continuous", "modern"])
def test_no_letter_changes_and_a_second_run_finds_nothing(layout):
    text = PECHA.replace("། །", "།།").replace("་", "་་", 3)
    once = fixed(text, layout)
    letters = re.compile("[^ཀ-ྼ]")
    assert letters.sub("", once) == letters.sub("", text)
    assert fixed(once, layout) == once


def test_changes_point_into_the_original_text():
    text = "དང།\nབཀྲ་་ཤིས།བདེ་ལེགས༑"
    for change in fix_punctuation(text, layout="continuous").change_log:
        if change.builds_on == ():
            assert text[change.start : change.end] == change.source


def test_a_rule_can_be_switched_off():
    assert fix_punctuation("དང།", disable=["PUN-NGA"]).text == "དང།"
    result = fix_punctuation("ཀ་\nཁ།", layout="modern", disable=["PUN-JOIN"])
    assert result.text == "ཀ་\nཁ།"


def test_the_pass_only_runs_when_asked_for():
    assert "punctuation" not in DEFAULT_TYPES
    assert normalize("དང།", types="punctuation").text == "དང་།"


def test_an_unknown_layout_is_an_error():
    with pytest.raises(ValueError, match="unknown layout 'pecha'"):
        punctuation_rounds("pecha")
    with pytest.raises(ValueError, match="unknown layout"):
        normalize("དང།", types="punctuation", layout="pecha")


@pytest.mark.parametrize("rule", PUNCTUATION_RULES, ids=lambda rule: rule.id)
def test_the_examples_are_what_the_rules_do(rule):
    if rule.id.startswith("PUN-VERSE"):
        return  # they need the lines around them: tested above
    vowels = rule.id == "PUN-GA-VOWEL"
    result = fix_punctuation(rule.source, layout="modern", ga_with_vowels=vowels)
    assert rule.id in [c.rule_id for c in result.change_log]
    if rule.status != SUGGESTED:
        assert result.text == rule.target
