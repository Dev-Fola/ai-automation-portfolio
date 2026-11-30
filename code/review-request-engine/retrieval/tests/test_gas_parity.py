"""The Apps Script port must retrieve exactly what the Python module retrieves."""
import json, shutil, subprocess, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from retrieval import TfidfIndex, load_archive_log

GAS = ROOT.parent / "Main_Controller.gs"  # code/review-request-engine/Main_Controller.gs


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_python_and_apps_script_agree(tmp_path):
    src = GAS.read_text(encoding="utf-8")
    start = src.index("// === RETRIEVAL (pure functions; mirrored")
    end = src.index("// === RETRIEVAL (pure functions) END ===")
    docs = load_archive_log(ROOT / "data" / "archive_log.csv")
    cases = json.loads((ROOT / "data" / "eval_reviews.json").read_text())
    payload = {"docs": [{"jobId": d.job_id, "stars": d.star_rating, "text": d.text} for d in docs],
               "cases": [{"review": c["review"], "stars": c["star_rating"], "service": c["service"]} for c in cases]}
    script = tmp_path / "parity.js"
    script.write_text(src[start:end] + """
const p = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const idx = rrBuildIndex_(p.docs);
console.log(JSON.stringify(p.cases.map(c => rrQuery_(idx, c.review, c.stars, c.service, 3).map(r => [r.jobId, r.score]))));
""", encoding="utf-8")
    js = json.loads(subprocess.run(["node", str(script)], input=json.dumps(payload), capture_output=True,
                                   text=True, check=True).stdout)
    idx = TfidfIndex(docs)
    py = [[[r.job_id, r.score] for r in idx.query(c["review"], c["star_rating"], 3, c["service"])] for c in cases]
    assert js == py
