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


def test_split_check_uses_resolved_paths_without_disclosing_them(tmp_path, capsys):
    from domscope.__main__ import main

    path = tmp_path / "split.jsonl"
    rows = [
        {"sample_id": key, "html_path": html, "source": key, "split": split}
        for key, split, html in [
            ("b", "train", "private.html"), ("a", "train", "./private.html"),
            ("c", "test", "other.html"), ("d", "val", "docs/../private.html"),
        ]
    ]
    command = ["check-splits", "--manifest", str(path)]
    path.write_text("\n".join(map(json.dumps, rows[:-1])), encoding="utf-8")
    assert main(command) == 0
    assert json.loads(capsys.readouterr().out)["shared_paths"] == 0
    path.write_text("\n".join(map(json.dumps, reversed(rows))), encoding="utf-8")
    assert main(command) == 1
    assert json.loads(capsys.readouterr().out) == {
        "shared_paths": 1, "groups": [{"train": ["a", "b"], "val": ["d"]}],
    }
    assert main(command + ["--max-samples", "3"]) == 2
    assert not capsys.readouterr().out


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

def test_shared_hostnames_ignore_case_and_missing_names(tmp_path, capsys):
    from domscope.__main__ import main

    path = tmp_path / "hosts.jsonl"
    rows = [
        {"sample_id": str(i), "html_path": f"{i}.html", "source": "fixture",
         "split": split, "hostname": host}
        for i, (split, host) in enumerate([
            ("train", "DEMO.example."), ("test", " demo.example "),
            ("val", None), ("train", ""), ("test", "api.demo.example"),
        ])
    ]
    path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    command = ["check-splits", "--manifest", str(path)]
    assert main(command) == 0
    capsys.readouterr()
    assert main(command + ["--by-hostname"]) == 1
    assert json.loads(capsys.readouterr().out) == {
        "shared_hostnames": 1, "groups": [{"train": ["0"], "test": ["1"]}],
    }


def test_label_gaps_respect_source_and_ignore_unknown_labels(tmp_path, capsys):
    from domscope.__main__ import main

    path = tmp_path / "split.jsonl"
    rows = [
        {"sample_id": str(i), "html_path": "absent.html", "source": source,
         "split": split, "label": label}
        for i, (source, split, label) in enumerate([
            ("a", "train", 0), ("a", "test", None), ("b", "test", 1),
        ])
    ]
    path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    args = ["profile", "--manifest", str(path), "--label-gaps"]
    assert main(args) == 0
    combined = json.loads(capsys.readouterr().out)
    assert combined["train"]["missing_labels"] == ["1"]
    assert combined["test"]["missing_labels"] == ["0"]
    assert main(args + ["--by-source"]) == 0
    grouped = json.loads(capsys.readouterr().out)
    assert grouped["a"]["test"]["missing_labels"] == ["0"]
    assert grouped["a"]["train"]["missing_labels"] == []
    assert grouped["b"]["test"]["missing_labels"] == []
