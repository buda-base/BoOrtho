"""Measure the context pass, with its real model, on transcriptions that a reviewer
corrected.

Usage::

    python scripts/evaluate_context.py test.parquet validation.parquet [--margins 1 2]
        [--model DIRECTORY]

The files are splits of
https://huggingface.co/datasets/BDRC/tibetan-spelling-correction-dataset and need pyarrow.
Their rows are single lines, in the order of the pages. They are joined again here, because
the model needs the passage around a syllable: line by line it finds less than half as much.
A suggestion is right when it is exactly what the reviewer wrote. Some of the others are
mistakes the reviewer left.
"""

from __future__ import annotations

import argparse
from collections import Counter

import pyarrow.parquet as parquet
from evaluate_lookalikes import edits, syllables

from boortho import context
from boortho.canonical import canonicalize
from boortho.context_model import CONTEXT_MODEL, load


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("files", nargs="+")
    parser.add_argument("--margins", nargs="+", type=float, default=[context.MARGIN])
    parser.add_argument("--model", default=CONTEXT_MODEL)
    args = parser.parse_args()

    model = load(args.model)
    for file in args.files:
        text, right, changed = "", {}, set()
        for row in parquet.read_table(file).to_pylist():
            source, target = canonicalize(row["source"]), canonicalize(row["target"])
            one_for_one, places = edits(source, target)
            right |= {len(text) + place: new for place, new in one_for_one.items()}
            changed |= {len(text) + place for place in places}
            text += source + "\n"
        total = len(syllables(text))
        for margin in args.margins:
            context.MARGIN = margin
            n: Counter[str] = Counter()
            for p in context.context_proposals(text, model):
                n["all"] += 1
                n["right"] += right.get(p.start) == p.target
                n["kept"] += p.start not in changed
            print(
                f"{file}, margin {margin}: {n['all']} suggestions in {total} syllables, "
                f"{n['right']} right ({n['right'] / max(1, n['all']):.0%}), "
                f"{n['kept']} where the reviewer changed nothing"
            )


if __name__ == "__main__":
    main()
