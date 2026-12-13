"""Materialize development documents only, outside the evaluation runner."""

import argparse
from pathlib import Path

from local_knowledge_assistant.application_eval import dataset


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    docs, _ = dataset(args.dataset, "dev")
    root = args.destination
    root.mkdir(parents=True, exist_ok=False)
    (root / "ATTRIBUTION.txt").write_text(
        "From SQuAD 2.0, Rajpurkar, Jia and Liang (2018), and Wikipedia contributors.\n"
        "https://rajpurkar.github.io/SQuAD-explorer/\n"
        "Selected paragraphs split into lines. CC BY-SA 4.0.\n"
        "https://creativecommons.org/licenses/by-sa/4.0/\n"
    )
    for name, body in docs.items():
        (root / name).write_text(body, encoding="utf-8")


if __name__ == "__main__":
    main()
