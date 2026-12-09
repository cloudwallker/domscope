"""Profile the label distribution of a JSONL manifest by dataset split before opening any HTML. Report sample counts, class counts and unlabeled examples separately."""
import argparse
import json
from pathlib import Path


def summarize(data):
    splits = {}
    ids = set()
    for row in data:
        sample = row["sample_id"]
        if sample in ids:
            raise ValueError("duplicate sample ID: " + sample)
        ids.add(sample)
        split = splits.setdefault(row["split"], {"samples": 0, "unlabeled": 0, "labels": {}})
        split["samples"] += 1
        label = row.get("label")
        if label is None:
            split["unlabeled"] += 1
        else:
            # Keep string labels distinct from numeric labels in JSON object keys.
            key = json.dumps(label, ensure_ascii=False, sort_keys=True)
            split["labels"][key] = split["labels"].get(key, 0) + 1
    return dict(sorted(splits.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="path to the saved input file")
    args = parser.parse_args()
    try:
        with args.input.open(encoding="utf-8-sig") as source:
            data = [json.loads(line) for line in source if line.strip()]
        result = summarize(data)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"Invalid input: {exc}\n")
    print(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
