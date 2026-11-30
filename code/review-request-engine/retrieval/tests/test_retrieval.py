import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from retrieval import TfidfIndex, PastResponse, clean_response, load_archive_log, log_retrieval, format_for_sheet

ARCHIVE = ROOT / "data" / "archive_log.csv"


def test_only_owner_approved_rows_and_footer_stripped():
    docs = load_archive_log(ARCHIVE)
    ids = {d.job_id for d in docs}
    assert "NR-1026" not in ids and "NR-1027" not in ids  # rejected
    assert "NR-1028" not in ids                           # pending owner review
    assert all("Drafted with AI" not in d.text for d in docs)


def test_client_filter():
    docs = load_archive_log(ARCHIVE, allowed_job_ids={"NR-1001", "NR-1002"})
    assert {d.job_id for d in docs} == {"NR-1001", "NR-1002"}


def test_keyword_match_ranks_first():
    idx = TfidfIndex(load_archive_log(ARCHIVE))
    top = idx.query("Tarp went on fast after the tree hit our roof", 5, service="emergency tarp service")
    assert top[0].job_id == "NR-1024"


def test_same_star_band_preferred():
    idx = TfidfIndex(load_archive_log(ARCHIVE))
    for r in idx.query("The gutters are falling off and nobody called back", 1, service="gutter installation"):
        assert r.star_rating <= 2


def test_returns_k_and_is_deterministic():
    idx = TfidfIndex(load_archive_log(ARCHIVE))
    a = idx.query("great job", 5, k=3)
    assert len(a) == 3 and a == idx.query("great job", 5, k=3)


def test_no_overlap_gives_zero_scores():
    idx = TfidfIndex([PastResponse("X1", 5, "roof shingles storm"), PastResponse("X2", 5, "gutters leaves")])
    assert all(r.score == 0 for r in idx.query("zzz qqq", 5))


def test_log_is_auditable(tmp_path):
    idx = TfidfIndex(load_archive_log(ARCHIVE))
    got = idx.query("leak near the chimney", 5, service="roof repair")
    entry = log_retrieval(tmp_path / "log.jsonl", "NR-9999", 5, got)
    line = json.loads((tmp_path / "log.jsonl").read_text().strip())
    assert line["job_id"] == "NR-9999" and [r["job_id"] for r in line["retrieved"]] == [g.job_id for g in got]
    assert format_for_sheet(got).count("|") == 2


def test_clean_response():
    assert clean_response("Thanks!\n\nDrafted with AI assistance. Approved by X.") == "Thanks!"
