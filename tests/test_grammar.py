"""The grammar pass: which constructions ask for another form, and which do not."""

import pytest

from boortho import SUGGESTED, explain, fix_grammar, normalize
from boortho.grammar import GRAMMAR_RULES, VERB_RULES, verb_forms


def changes(text, **options):
    result = fix_grammar(text, **options)
    assert result.text == text  # it only suggests
    assert all(c.status == SUGGESTED for c in result.change_log)
    assert all(text[c.start : c.end] == c.source for c in result.change_log)
    return [(c.source, c.target, c.rule_id) for c in result.change_log]


@pytest.mark.parametrize("rule", GRAMMAR_RULES, ids=lambda rule: rule.id)
def test_every_example_is_found_and_its_correction_left_alone(rule):
    [(source, target, rule_id)] = changes(f"{rule.source}།")

    assert rule_id == rule.id
    assert rule.source.replace(source, target, 1) == rule.target
    assert changes(f"{rule.target}།") == []


@pytest.mark.parametrize(
    "text",
    [
        "འབྲིར་བཅུག་པར་འགྱུར།",  # with an agent: as if he had had it written
        "མ་འགགས་པར་འགྱུར།",
        "བདེ་མཆོག་གི་སྐོར་ནས།",  # after a genitive, a noun
        "ད་ལྟ་ནས།",
        "འགྲོ་བའི་སྐྱབས་ཅིག",
        "གཏོར་མ་བྱིན་ནས།",  # མ is the end of a noun
        "ཕྲིན་ལས་སོགས།",  # and ལས a noun
        "བླང་། ནས།",  # another phrase
        "ལེགས་བྱས་བཞིན་དུ།",  # like a good deed
        "སྐྱེས་ནུས་མཐུ།",  # ནུས is a noun, power
        "མ་བྱས་པར་ནུས་པ་མེད།",  # without having done it
        "བྱིན་རློབས་ནུས་པ།",
        "དགེ་བའི་མི་བྱུང་བའི།",  # མི is a person
        "མི་བཅུས།",  # ten people
        "མི་གྲུབ་ནས།",  # ནས asks for the past
        "",
        "abc",
    ],
)
def test_what_is_left_alone(text):
    assert changes(text) == []


def test_the_particle_follows_the_new_form():
    assert changes("བཅིངས་པར་བྱ།") == [("བཅིངས་པར", "བཅིང་བར", "GRA-BYA")]
    assert changes("སྐྱོབ་ཅིག") == [("སྐྱོབ་ཅིག", "སྐྱོབས་ཤིག", "GRA-CIG")]


@pytest.mark.parametrize(
    "source, target, rule_id",
    [
        ("བཀོད་པར་མི་ནུས།", "འགོད", "GRA-NUS"),
        ("ཡང་མི་གྲུབ་པ།", "འགྲུབ", "GRA-MI"),
        ("སྐྱེས་བཞིན་པའི།", "སྐྱེ", "GRA-BZHIN"),
    ],
)
def test_other_places_of_the_same_constructions(source, target, rule_id):
    assert [(new, rule) for _, new, rule in changes(source)] == [(target, rule_id)]


def test_a_particle_that_need_not_change_is_left_out():
    assert changes("བཟུང་བར་བྱ།") == [("བཟུང", "གཟུང", "GRA-BYA")]


def test_a_line_break_does_not_end_a_phrase():
    assert changes("བཟུང་\nབར་བྱ།") == [("བཟུང", "གཟུང", "GRA-BYA")]


def test_signs_of_emphasis_are_read_through():
    assert changes("བཟུང༵་བར་བྱ།") == [("བཟུང༵", "གཟུང", "GRA-BYA")]


def test_a_rule_can_be_switched_off():
    assert changes("བཟུང་བར་བྱ།", disable=["GRA-BYA"]) == []


def test_it_does_not_run_by_default():
    assert normalize("བཟུང་བར་བྱ།").change_log == []


def test_the_table_only_has_rules_that_exist():
    forms = verb_forms()

    assert {rule for rule, _ in forms} == {rule.id for rule in VERB_RULES}
    # What a construction takes is never replaced in it.
    assert not [k for k, right in forms.items() if (k[0], right) in forms]
    assert explain("GRA-BYA").description == "པར་བྱ takes the future"


@pytest.mark.parametrize(
    "source, target, rule_id",
    [
        ("མཛོད། །ཞེས", "ཅེས", "GRA-CES"),
        ("མགོན་པོ་དག །ཞེས", "ཅེས", "GRA-CES"),  # དག ends in ག
        ("རེངས་བ་དང་།", "པ", "GRA-PA"),
        ("མཐོང་པའི།", "བའི", "GRA-PA"),
        ("དག་བ་ཤ་སྟག", "པ", "GRA-PA"),  # not བ་ཤ་ཀ, a plant
        ("སྟོང་བ་མེད།", "པ", "GRA-PA"),
        ("འགྲུབ་པ་ཤོག།", "པར", "GRA-WISH"),
        ("བཅིངས་ཞིང་།", "ཤིང", "GRA-ZHING"),
        ("ཟིལ་གྱི་མནན་པའི", "གྱིས", "GRA-CASE"),
        ("སྡུག་བསྔལ་གྱི་ཟིན་ཚེ།", "གྱིས", "GRA-CASE"),  # the verb alone has a row
        ("རིན་པོ་ཆེའི་བརྒྱན་པ།", "ཆེས", "GRA-AGENT"),
    ],
)
def test_the_form_of_a_particle(source, target, rule_id):
    assert [(new, rule) for _, new, rule in changes(source)] == [(target, rule_id)]


@pytest.mark.parametrize(
    "text",
    [
        "སངས་རྒྱས་ཞིང་།",  # the realm of a Buddha
        "གསུངས་ཞིང་ཁམས།",
        "བཀྲ་ཤིས་པ་ཤོག།",  # as it is said at a feast
        "རོལ་པ་མཛོད།",
        "གྱུར་བ། གྱུར་པ།",  # both are right
        "མཐོང་པ་དན།",  # བ་དན, a banner: not this rule's concern
        "སྐུ་ལུས་བ་སྤུ་",  # pores
        "སངས་རྒྱས་བ་སྤུའི་བུ་ག",
        "རིགས་བ་ལང་དང་།",  # an ox
        "སྨན་བ་གཅིན་དང་།",  # cow's urine
        "བསིལ་གསུམ་བ་ཤ་ཀ།",
        "མིག་སྨན་བའི་འོ་མའི་",  # cow's milk
        "ཆུ་གླིང་བས་མཐའ།",  # outskirts
        "དགེ་སློང་པ་ཚབ།",  # a name
        "ལྷ་ཡི་གནས།",
        "རྒྱལ་ཅེས། རྒྱལ། ཅེས། རྒྱལ། ཞེས",  # it once ended in ད
        "ཧཱུྃ། ཅེས",
        "།ཅེས",
    ],
)
def test_particles_that_are_left_alone(text):
    assert changes(text) == []
