"""The context pass: when it follows its model, and how the model is asked."""

import pytest

from boortho import DEFAULT_TYPES, SUGGESTED, Better, explain, fix_context, normalize
from boortho.context import MARGIN
from boortho.context_model import LENGTH, SyllableReader, _windows


class FakeModel:
    """Finds `better` spellings, each with its margin, wherever the written one stands."""

    def __init__(self, **better):
        self.better = better
        self.read = []

    def judge(self, syllables):
        self.read.append(list(syllables))
        return [Better(*self.better[s]) if s in self.better else None for s in syllables]


def changes(text, disable=(), **better):
    result = fix_context(text, disable=disable, context_model=FakeModel(**better))
    assert result.text == text  # it only suggests
    return [(c.start, c.source, c.target, c.rule_id, c.status) for c in result.change_log]


def test_what_fits_far_better_is_suggested():
    assert changes("དེ་ཡི་མངུན་ན།", མངུན=("མདུན", 3.0)) == [
        (6, "མངུན", "མདུན", "CTX-SYLLABLE", SUGGESTED)
    ]


def test_what_fits_a_little_better_is_not():
    assert changes("དེ་ཡི་མངུན་ན།", མངུན=("མདུན", MARGIN)) == []
    assert changes("དེ་ཡི་མངུན་ན།", མངུན=("མདུན", MARGIN + 0.01))


def test_the_model_reads_the_whole_text_with_its_shads():
    model = FakeModel()
    fix_context("ཀ་ཁ། །ག་ང་།", context_model=model)
    assert model.read == [["ཀ", "ཁ", "།", "།", "ག", "ང", "།"]]


@pytest.mark.parametrize("text", ["ཨོཾ་མངུན་སྭཱ་ཧཱ།", "བཛྲ་མངུན་པ།"])
def test_what_is_near_sanskrit_is_left_alone(text):
    assert changes(text, མངུན=("མདུན", 9.0)) == []


def test_the_rule_can_be_switched_off():
    assert changes("མངུན།", disable=["CTX-SYLLABLE"], མངུན=("མདུན", 9.0)) == []


def test_the_pass_only_runs_when_asked_for():
    assert "context" not in DEFAULT_TYPES
    result = normalize(
        "མངུན།", types="context", context_model=FakeModel(མངུན=("མདུན", 9.0))
    )
    assert result.change_log[0].replacement_type == "context"


def test_an_empty_text():
    assert changes("") == []


def test_the_rule_is_explained():
    rule = explain("CTX-SYLLABLE")
    assert changes(rule.source, **{rule.source: (rule.target, 9.0)})[0][2] == rule.target


@pytest.mark.parametrize("length", [0, 1, LENGTH, LENGTH + 1, 5 * LENGTH + 77])
def test_each_syllable_is_judged_once_and_away_from_the_ends(length):
    judged = []
    for first, start, end in _windows(length):
        assert first <= start < end <= first + LENGTH
        assert start == 0 or start - first >= LENGTH // 4
        assert end == length or first + LENGTH - end >= LENGTH // 4
        judged += range(start, end)
    assert judged == list(range(length))


def test_the_answers_of_the_model_are_read():
    np = pytest.importorskip("numpy")
    vocabulary = ["།", "<unk>", "<mask>", "<pad>", "མངུན", "མདུན"]

    class Session:
        """Prefers མདུན to མངུན, and has nothing to say about the rest."""

        def run(self, outputs, feed):
            ids = feed["syllables"]
            assert ids.shape[0] == 1 and ids.shape[1] <= LENGTH
            wrong = ids == 4
            return np.where(wrong, 5, 3), np.where(wrong, 2.5, -1e9)

    found = SyllableReader(Session(), vocabulary).judge(["ཀ", "མངུན", "།"] * 300)
    assert found == [None, Better("མདུན", 2.5), None] * 300
