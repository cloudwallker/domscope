import json
from pathlib import Path
import subprocess
import sys

SCRIPT = Path(__file__).resolve().parents[1] / "domscope/split_profile.py"


def test_profile_uses_manifest_contract_without_opening_pages(tmp_path):
    row = {"sample_id": "one", "html_path": "missing.html", "source": "fixture",
           "split": "val", "label": 1}
    path = tmp_path / "manifest.jsonl"

    def run(text):
        path.write_text(text, encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True)

    valid = run(json.dumps(row) + "\n" + json.dumps({**row, "sample_id": "two", "label": None}))
    assert valid.returncode == 0
    assert json.loads(valid.stdout)["val"] == {"samples": 2, "labels": {"1": 1}, "unlabeled": 1}
    for invalid in (json.dumps({**row, "split": "val2"}), json.dumps({**row, "label": "1"}),
                    json.dumps(row)[:-1] + ', "label":0}', json.dumps(row) + "\n" + json.dumps(row)):
        failed = run(invalid)
        assert failed.returncode == 2 and not failed.stdout


def test_source_balance_uses_manifest_limits_and_keeps_missing_labels(tmp_path, capsys):
    from domscope.__main__ import main

    path = tmp_path / "split.jsonl"
    rows = [
        {"sample_id": str(i), "html_path": "absent.html", "source": source,
         "split": split, "label": label}
        for i, (source, split, label) in enumerate([
            ("b", "train", 1), ("a", "train", None), ("a", "test", 0),
        ])
    ]
    path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    command = ["profile", "--manifest", str(path)]
    assert main(command + ["--by-source"]) == 0
    groups = json.loads(capsys.readouterr().out)
    assert list(groups) == ["a", "b"]
    assert groups["a"]["train"]["unlabeled"] == 1
    assert groups["a"]["test"]["labels"] == {"0": 1}
    assert groups["b"]["train"]["labels"] == {"1": 1}
    assert main(command) == 0
    assert json.loads(capsys.readouterr().out)["train"]["samples"] == 2
    assert main(command + ["--max-samples", "2"]) == 2
    assert not capsys.readouterr().out
