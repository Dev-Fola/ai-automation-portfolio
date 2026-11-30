import csv, json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent


def test_mock_run(tmp_path):
    out = tmp_path / "out"
    subprocess.run([sys.executable, str(ROOT / "src/run_eval.py"), "--mock", "--out", str(out)], check=True)
    rows = list(csv.DictReader(open(out / "results.csv")))
    assert len(rows) == 20
    log = [json.loads(l) for l in open(out / "retrieval_log.jsonl")]
    assert len(log) == 10 and all(len(e["retrieved"]) == 3 for e in log)
    assert (out / "SUMMARY.md").exists() and (out / "DRAFTS.md").exists()
