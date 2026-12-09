"""Profile the label distribution of a JSONL manifest by dataset split before opening any HTML. Report sample counts, class counts and unlabeled examples separately."""
import argparse
import json
from pathlib import Path

if __package__:
    from .manifest import load_manifest
else:
    from manifest import load_manifest


def summarize(samples):
    splits = {}
    for sample in samples:
        split = splits.setdefault(sample.split, {"samples": 0, "unlabeled": 0, "labels": {}})
        split["samples"] += 1
        label = sample.label
        if label is None:
            split["unlabeled"] += 1
        else:
            key = str(label)
            split["labels"][key] = split["labels"].get(key, 0) + 1
    return dict(sorted(splits.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="path to the saved input file")
    args = parser.parse_args()
    try:
        result = summarize(load_manifest(args.input))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"Invalid input: {exc}\n")
    print(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
