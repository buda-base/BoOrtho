"""The model behind the context pass: an encoder over whole syllables, on a CPU.

It reads 512 syllables at a time, and each syllable is judged in the passage where it is
furthest from the ends. A syllable that was too rare in its training texts has no number
of its own and is never judged.

This needs `pip install "boortho[context]"`. Nothing here is imported until the context
pass runs.
"""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from typing import Any

from boortho.context import Better
from boortho.model_files import ModelUnavailable, directory, load_onnx

CONTEXT_MODEL = "BDRC/Bo-Syllable-BERT@790a68cbfea4d97b68560a40bc3a3fb9f68c011a"
LENGTH = 512  # syllables read together
_STEP = LENGTH // 2
_UNKNOWN = 1


class ContextModelUnavailable(ModelUnavailable):
    """The context model, or the libraries it needs, cannot be had."""


def load(where: str | os.PathLike[str] = CONTEXT_MODEL) -> SyllableReader:
    """The model, from a local directory or from Hugging Face (`repo` or
    `repo@revision`), where it is downloaded once."""
    files = ["model.int8.onnx", "vocab.json"]
    try:
        from huggingface_hub.errors import RepositoryNotFoundError
    except ImportError as error:
        raise ContextModelUnavailable(
            "the context pass needs its model's libraries: "
            'pip install "boortho[context]"'
        ) from error
    try:
        found = directory(where, files)
        session = load_onnx(found / files[0])
    except ImportError as error:
        raise ContextModelUnavailable(
            "the context pass needs its model's libraries: "
            'pip install "boortho[context]"'
        ) from error
    except RepositoryNotFoundError as error:
        raise ContextModelUnavailable(
            f"no access to the context model ({where}). It is private: log in with "
            "`hf auth login`, or give your own as `context_model`"
        ) from error
    return SyllableReader(
        session, json.loads((found / files[1]).read_text(encoding="utf-8"))
    )


class SyllableReader:
    """A `boortho.context.ContextModel`.

    `session` takes the numbers of the syllables and gives, for each, the number of the
    best of the spellings it can be confused with, and its margin. `vocabulary` lists the
    syllables in the order of their numbers.
    """

    def __init__(self, session: Any, vocabulary: Sequence[str]) -> None:
        self._session = session
        self._vocabulary = vocabulary
        self._numbers = {syllable: i for i, syllable in enumerate(vocabulary)}

    def judge(self, syllables: Sequence[str]) -> list[Better | None]:
        import numpy as np

        ids = np.array([self._numbers.get(s, _UNKNOWN) for s in syllables], np.int64)
        found: list[Better | None] = []
        for first, start, end in _windows(len(ids)):
            better, margin = self._session.run(
                None, {"syllables": ids[None, first : first + LENGTH]}
            )
            found += [
                Better(self._vocabulary[better[0, i]], float(margin[0, i]))
                if margin[0, i] > 0
                else None
                for i in range(start - first, end - first)
            ]
        return found


def _windows(length: int) -> list[tuple[int, int, int]]:
    """(first, start, end): read from `first` on, judge [start, end)."""
    windows, start = [], 0
    while start < length:
        first = max(0, start - _STEP // 2)
        last = first + LENGTH
        end = length if last >= length else last - _STEP // 2
        windows.append((first, start, end))
        start = end
    return windows
