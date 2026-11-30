import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from scoring import rule_checks, chrf, longest_copied_run

CLIENT = {"city": "Plano"}
PERSONA = {"forbidden_phrases": "best roofer, cheap roof, technician name, employee name"}
CASE = {"service": "roof repair", "staff_names": ["Carlos"]}


def test_rules_pass():
    r = rule_checks("Thanks for trusting us with your roof repair in Plano. See you around the neighborhood!", CASE, CLIENT, PERSONA)
    assert r["all_rules_pass"]


def test_rules_catch_violations():
    r = rule_checks("Carlos is the best roofer! Our AI wrote this.", CASE, CLIENT, PERSONA)
    assert not r["no_staff_names"] and not r["no_forbidden_phrases"] and not r["no_ai_mention"]
    assert not r["mentions_service_and_city"] and not r["all_rules_pass"]


def test_staff_name_is_whole_word():
    assert rule_checks("roof repair in Plano by our carlossian crew", CASE, CLIENT, PERSONA)["no_staff_names"]


def test_chrf_bounds():
    assert chrf("same text here", "same text here") == 100.0
    assert chrf("abc", "xyz") < 10


def test_copied_run():
    assert longest_copied_run("we hold ourselves to a high bar", ["That isn't the standard we hold ourselves to."]) == 4
