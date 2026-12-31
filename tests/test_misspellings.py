"""The misspelling pass: a table of words, and where it may be used."""

import pytest

from boortho import SUGGESTED, explain, fix_misspellings, normalize
from boortho.misspellings import MISSPELLING_RULES, misspellings


def changes(text, **options):
    result = fix_misspellings(text, **options)
    assert result.text == text  # it only suggests
    assert all(c.status == SUGGESTED for c in result.change_log)
    assert all(text[c.start : c.end] == c.source for c in result.change_log)
    return [(c.source, c.target, c.rule_id) for c in result.change_log]


@pytest.mark.parametrize("rule", MISSPELLING_RULES, ids=lambda rule: rule.id)
def test_every_example_is_found_and_its_correction_left_alone(rule):
    assert changes(f"{rule.source}།") == [(rule.source, rule.target, rule.id)]
    assert changes(f"{rule.target}།") == []


def test_a_word_with_an_ending():
    assert changes("ཟབ་མོ་གཅིག་བུར་གནས།") == [("གཅིག་བུར", "གཅིག་པུར", "MIS-WORD")]
    assert changes("བྲམ་ཟེའུ་ཞིག།") == []  # another ending, not a mistake for ཟེའི


def test_common_sanskrit_words():
    assert changes("སརྦ་མདྒ་ལཾ།") == [("མདྒ", "མངྒ", "MIS-SANSKRIT")]
    assert changes("དཀྱིལ་འཁོར་མནྜལ།") == [("མནྜལ", "མཎྜལ", "MIS-SANSKRIT")]
    assert changes("མུདྒ།") == []  # mudga is a word


def test_a_stack_that_sanskrit_does_not_have():
    assert changes("བུངྔྷཱཡ།") == [("བུངྔྷཱཡ", "བུདྡྷཱཡ", "MIS-STACK")]


@pytest.mark.parametrize("text", ["རྔ་ཡབ།", "རྔམས་པའི།", "དངྲོུབ།", "སིངྷ།", "ཨརྑྷཾ།", "ཐླྷིཾ།", "ཀཌྜྷྱ།"])
def test_stacks_of_tibetan_of_contractions_and_of_mantras_stay(text):
    assert changes(text) == []


def test_only_whole_syllables_of_one_phrase():
    assert changes("བྱུང་། ཆུབ་པ།") == []
    assert changes("བྱུང་ཆུབས།") == []


def test_a_final_particle_or_a_line_break_does_not_hide_it():
    assert changes("བྱུང་\nཆུབ་ལ།") == [("བྱུང་\nཆུབ", "བྱང་ཆུབ", "MIS-WORD")]


def test_a_particle_attached_to_the_word_is_kept():
    assert changes("ལྟ་ཕུའི།") == [("ལྟ་ཕུའི", "ལྟ་བུའི", "MIS-WORD")]
    assert changes("ལྟ་བུའི།") == []


def test_what_is_left_alone():
    assert changes("ཤེས་རབ་ཡུམ།") == []  # not ཡབ་ཡུམ: རབ belongs to ཤེས་རབ
    assert changes("") == changes("abc") == []


def test_a_rule_can_be_switched_off():
    assert changes("ངྷརྨ།", disable=["MIS-SANSKRIT"]) == []


def test_it_does_not_run_by_default():
    assert normalize("ངྷརྨ།").change_log == []


def test_the_table_does_not_contradict_itself():
    table = misspellings()

    assert not [w for w, (_, right) in table.items() if right in table or right == w]
    assert explain("MIS-WORD").replacement_type == "misspelling"
