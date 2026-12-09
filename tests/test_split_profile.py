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
