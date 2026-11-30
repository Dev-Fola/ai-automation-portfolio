"""Compare review-response drafts with and without retrieval.

For each of the 10 evaluation reviews:
  1. Retrieve the 3 most similar approved past responses (logged to results/retrieval_log.jsonl).
  2. Draft a response WITHOUT examples (the current production prompt).
  3. Draft a response WITH the 3 retrieved examples.
  4. Score both: rule checks, voice match to a held-out reference, copy check.
  5. Optional blind judge: an LLM picks the better response, shown in both orders
     to cancel out position bias.

Every model response is cached in results/raw/, so an interrupted run resumes.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from llm import GeminiClient, LLMError, MockClient  # noqa: E402
from prompt import system_prompt, user_message  # noqa: E402
from retrieval import TfidfIndex, load_archive_log, log_retrieval  # noqa: E402
from scoring import COPY_RUN_LIMIT, chrf, longest_copied_run, rule_checks  # noqa: E402

JUDGE_VOICE_SAMPLES = ["NR-1001", "NR-1005", "NR-1007"]


def load_env() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def cached(client, cache: Path, system: str, user: str) -> str:
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    text = client.generate(system, user)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(text, encoding="utf-8")
    return text


def judge_prompt(voice_samples: list[str], review: str, stars: int, a: str, b: str) -> tuple[str, str]:
    system = ("You evaluate public replies a local roofing business posts to customer reviews. "
              "Here are replies the owner approved in the past, showing the business's voice:\n"
              + "\n".join(f'- "{s}"' for s in voice_samples))
    user = (f'Customer review ({stars} stars): "{review}"\n\nResponse A: "{a}"\n\nResponse B: "{b}"\n\n'
            "Which response is better as this business's public reply? Consider: it responds to the "
            "specifics of this review, the tone fits the star rating, it sounds like the business's voice, "
            "and it is natural rather than generic. Answer with exactly one letter: A or B.")
    return system, user


def pick(text: str) -> str | None:
    t = text.strip().upper()
    return t[0] if t[:1] in ("A", "B") else None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mock", action="store_true", help="Offline mock model (no key, no cost)")
    ap.add_argument("--model", default=None)
    ap.add_argument("--no-judge", action="store_true", help="Skip the LLM judge step")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    load_env()

    cfg = json.loads((ROOT / "data" / "client.json").read_text())
    client_cfg, persona = cfg["client"], cfg["persona"]
    cases = json.loads((ROOT / "data" / "eval_reviews.json").read_text())
    archive = load_archive_log(ROOT / "data" / "archive_log.csv")
    index = TfidfIndex(archive)
    by_id = {d.job_id: d for d in archive}

    llm = MockClient() if args.mock else GeminiClient(model=args.model)
    out = Path(args.out) if args.out else ROOT / ("results-mock" if args.mock else "results")
    raw = out / "raw" / llm.model
    log_path = out / "retrieval_log.jsonl"
    if log_path.exists():
        log_path.unlink()

    rows, judge_rows, drafts_md = [], [], ["# Drafts, side by side", ""]
    for n, case in enumerate(cases, 1):
        jid, stars, review = case["job_id"], case["star_rating"], case["review"]
        examples = index.query(review, stars, k=3, service=case["service"])
        log_retrieval(log_path, jid, stars, examples)
        try:
            plain = cached(llm, raw / f"{jid}.without.txt",
                           system_prompt(client_cfg, persona, case["service"]), user_message(stars, review))
            grounded = cached(llm, raw / f"{jid}.with.txt",
                              system_prompt(client_cfg, persona, case["service"], examples), user_message(stars, review))
        except LLMError as e:
            print(f"\nStopped at {jid}: {e}\nRe-run the same command later to resume.")
            break

        for mode, draft in (("without_retrieval", plain), ("with_retrieval", grounded)):
            rc = rule_checks(draft, case, client_cfg, persona)
            rows.append({"job_id": jid, "stars": stars, "mode": mode, "words": len(draft.split()),
                         **rc, "voice_chrf": chrf(draft, case["reference"]),
                         "longest_copied_run": longest_copied_run(draft, [e.text for e in examples]),
                         "model": llm.model})

        if not args.no_judge:
            samples = [by_id[i].text for i in JUDGE_VOICE_SAMPLES if i in by_id]
            votes = []
            try:
                for order, (a, b) in (("grounded_first", (grounded, plain)), ("plain_first", (plain, grounded))):
                    s, u = judge_prompt(samples, review, stars, a, b)
                    choice = pick(cached(llm, raw / f"{jid}.judge.{order}.txt", s, u))
                    if choice:
                        grounded_won = (choice == "A") == (order == "grounded_first")
                        votes.append("with" if grounded_won else "without")
            except LLMError as e:
                print(f"\nJudge stopped at {jid}: {e}")
            verdict = (votes[0] if len(votes) == 2 and votes[0] == votes[1]
                       else "tie (position-dependent)" if len(votes) == 2 else "incomplete")
            judge_rows.append({"job_id": jid, "votes": "/".join(votes), "verdict": verdict})

        drafts_md += [f"## {jid} ({stars} stars, {case['service']})", f"> {review}", "",
                      f"**Retrieved:** " + ", ".join(f"{e.job_id} ({e.star_rating}-star, score {e.score})" for e in examples), "",
                      f"**Without retrieval:** {plain}", "", f"**With retrieval:** {grounded}", ""]
        print(f"[{n}/{len(cases)}] {jid} done", flush=True)

    if not rows:
        return
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    if judge_rows:
        with open(out / "judge.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(judge_rows[0].keys()))
            w.writeheader()
            w.writerows(judge_rows)
    (out / "DRAFTS.md").write_text("\n".join(drafts_md) + "\n", encoding="utf-8")
    write_summary(out, rows, judge_rows, llm.model)


def write_summary(out: Path, rows: list[dict], judge_rows: list[dict], model: str) -> None:
    def agg(mode):
        rs = [r for r in rows if r["mode"] == mode]
        pct = lambda k: sum(1 for r in rs if r[k]) / len(rs)
        return {
            "n": len(rs),
            "all_rules": pct("all_rules_pass"), "no_staff": pct("no_staff_names"),
            "under_60": pct("under_60_words"), "service_city": pct("mentions_service_and_city"),
            "no_ai": pct("no_ai_mention"), "no_forbidden": pct("no_forbidden_phrases"),
            "chrf": sum(r["voice_chrf"] for r in rs) / len(rs),
            "copied": sum(1 for r in rs if r["longest_copied_run"] >= COPY_RUN_LIMIT),
            "max_run": max(r["longest_copied_run"] for r in rs),
        }
    a, b = agg("without_retrieval"), agg("with_retrieval")
    log = [json.loads(l) for l in open(out / "retrieval_log.jsonl")]
    picks = [x for e in log for x in e["retrieved"]]
    zero = sum(1 for x in picks if x["score"] == 0)
    p = lambda x: f"{x * 100:.0f}%"
    lines = [f"# Results: review responses with vs without retrieval ({model}, {a['n']} reviews)", "",
             "| Metric | Without retrieval | With retrieval |", "|---|---|---|",
             f"| Passed every hard rule | {p(a['all_rules'])} | {p(b['all_rules'])} |",
             f"| No staff names | {p(a['no_staff'])} | {p(b['no_staff'])} |",
             f"| Under 60 words | {p(a['under_60'])} | {p(b['under_60'])} |",
             f"| Mentions service + city | {p(a['service_city'])} | {p(b['service_city'])} |",
             f"| No AI mention | {p(a['no_ai'])} | {p(b['no_ai'])} |",
             f"| No forbidden phrases | {p(a['no_forbidden'])} | {p(b['no_forbidden'])} |",
             f"| Voice match to reference (chrF, 0-100) | {a['chrf']:.1f} | {b['chrf']:.1f} |",
             f"| Drafts copying {COPY_RUN_LIMIT}+ words from an example | {a['copied']} | {b['copied']} |",
             f"| Longest copied run (words) | {a['max_run']} | {b['max_run']} |",
             "", f"**Retrieval:** {len(picks)} examples retrieved; {zero} had no keyword overlap with the review "
             "and were chosen only for matching the star rating."]
    if judge_rows:
        with_w = sum(1 for j in judge_rows if j["verdict"] == "with")
        without_w = sum(1 for j in judge_rows if j["verdict"] == "without")
        ties = len(judge_rows) - with_w - without_w
        lines += ["", "**Blind judge** (same model, each pair shown in both orders; a win needs both orders to agree):",
                  f"with retrieval {with_w} · without {without_w} · tie or position-dependent {ties}"]
    lines += ["", "The copied-run check for 'without retrieval' measures overlap with the same 3 examples,",
              "which that draft never saw, so it is a baseline for chance overlap.",
              "", "Generated by `src/run_eval.py`. See DRAFTS.md for every draft and retrieval_log.jsonl for what was retrieved."]
    (out / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out / 'SUMMARY.md'}")


if __name__ == "__main__":
    main()
