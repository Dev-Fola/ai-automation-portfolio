# Retrieval for the Review Request Engine

[![Tests](https://github.com/Dev-Fola/ai-automation-portfolio/actions/workflows/retrieval-tests.yml/badge.svg)](https://github.com/Dev-Fola/ai-automation-portfolio/actions/workflows/retrieval-tests.yml)

Grounds AI-drafted review responses in the business's **own owner-approved past responses**, so new drafts sound like that business instead of a generic template.

**Status:** built and tested, not yet in production with paying customers. All sample data below is fictional.

## How it works

```mermaid
flowchart LR
    R[New review<br/>+ star rating + service] --> Q[TF-IDF query]
    A[(Archive_Log<br/>owner-approved responses<br/>for this client only)] --> I[TF-IDF index]
    I --> Q
    Q --> K[Top 3 similar<br/>same star band first]
    K --> P[Draft prompt<br/>+ 3 voice examples]
    P --> C[LLM draft]
    K --> L[Retrieval log<br/>which Job_IDs, what score]
    C --> H[Owner reviews<br/>before posting]
```

1. **Corpus:** rows from the `Archive_Log` sheet (`Job_ID`, `Star_Rating`, `AI_Response_Draft`, `Final_Post_Status`). Only rows the owner **approved or posted** are used. Pending and rejected drafts are skipped, and the compliance footer is stripped so boilerplate doesn't drive matching. In Apps Script, rows are joined to `DB_Jobs` so a client only ever retrieves its own responses.
2. **Matching:** TF-IDF with cosine similarity, written in plain Python (no libraries, no API, no cost). The query is the service type plus the review text.
3. **Star band first:** a 1-star complaint is matched with the business's past complaint responses before anything else, because the right voice for an apology is different from the right voice for a thank-you.
4. **Prompt:** the same prompt as production, plus the 3 examples and an instruction to match the voice without copying sentences or reusing details.
5. **Audit trail:** every draft logs which past responses grounded it, with scores. In Python that's `results/retrieval_log.jsonl`; in Apps Script it's a new `Retrieved_Job_IDs` column in `Archive_Log` (for example `NR-1024:0.57|NR-1011:0.24|NR-1002:0.05`).

Production runs in Google Apps Script, so the retrieval is ported line for line into [`../Main_Controller.gs`](../Main_Controller.gs). A test runs both versions on the same data and checks they retrieve identical results.

## Evaluation

10 fictional reviews for a fictional roofing company, each drafted twice by the same model: once with the current production prompt, once with the 3 retrieved examples added. Each review also has a held-out reference response written in the business's established voice, which is never shown to the model.

| Check | What it measures |
|---|---|
| Hard rules | The production prompt's rules: no staff names (several reviews name staff on purpose), under 60 words, service + city mentioned, no AI mention, no forbidden phrases |
| Voice match | chrF (character n-gram F-score, 0–100) between the draft and the held-out reference |
| Copy check | Longest run of words copied verbatim from a retrieved example (8+ counts as copying) |
| Blind judge | The model picks the better reply with the two drafts in both orders; it only counts as a win if both orders agree |

### Results

Model: `gemini-3.1-flash-lite` (free tier) · 10 fictional reviews · 1 run

| Metric | Without retrieval | With retrieval |
|---|---|---|
| Passed every hard rule | 60% (6/10) | 80% (8/10) |
| Under 60 words | 60% | 80% |
| No staff names (4 reviews named staff) | 100% | 100% |
| Service + city mentioned, no AI mention, no forbidden phrases | 100% | 100% |
| Voice match to held-out reference (chrF, 0–100) | 43.4 | 61.5 |
| Blind judge wins (both orders agree) | 0 | **10 of 10** |
| Drafts reusing 8+ words from an example | 0 | 8 |

Full output: [`results/SUMMARY.md`](results/SUMMARY.md), every draft side by side in [`results/DRAFTS.md`](results/DRAFTS.md), and the audit trail of what was retrieved for each draft in [`results/retrieval_log.jsonl`](results/retrieval_log.jsonl).

### What I found

1. **Grounded drafts sounded like the business.** Voice match rose from 43 to 62, and the blind judge preferred the grounded draft for all 10 reviews in both orders. Without examples, the model can't know this business's habits, like closing positive replies with "Here's to a dry, quiet roof through storm season" or asking unhappy customers to call the office.
2. **Complaint replies improved the most.** For 1- and 2-star reviews, the grounded drafts apologized and asked the customer to call the office, the way the business handles complaints. The ungrounded drafts tended to defend the company and pitch other services.
3. **"Don't copy" was only partly followed.** 8 of 10 grounded drafts reused 8+ words from an example. Every reused run was one of the business's recurring phrases (its sign-off, its apology line, its standard opener), not a detail from another customer's job. That's arguably the voice working, but the check can't tell a house phrase from a copied detail yet.
4. **Two problems retrieval didn't fix.** Both versions pushed SEO phrases like "storm damage roofing in Plano" into replies where they don't belong, because the production prompt asks for them. And one grounded draft called an emergency tarp job a "roof replacement." The owner-review step before posting still matters.
5. **Keyword matching hit its limit on schedule.** In 4 of 30 retrievals, the examples shared no words with the review and were picked by star rating alone. The skylight complaint ("still drips when it rains hard") matched nothing about skylights.

These are directional results: 10 fictional reviews, one model, one run. The reference responses and the judge's voice samples come from the same sample business, so they reward its voice by design.

## Run it (free)

```bash
pip install -r requirements.txt
python -m pytest -q             # 15 tests, including Python vs Apps Script parity (needs Node.js; skipped if absent)
python src/run_eval.py --mock   # offline dry run, no key needed

copy .env.example .env          # macOS/Linux: cp .env.example .env
# paste a free Gemini key after GEMINI_API_KEY=
python src/run_eval.py          # 20 drafts + 20 judge calls on Gemini's free tier
```

Production drafts with Claude; the evaluation uses Gemini's free tier so it costs nothing. The prompt is the same either way.

## Limits (honest version)

- **Keyword-level, not semantic.** TF-IDF matches words, not meaning: "drips" doesn't match "drip," and "leak" doesn't match "water coming through the ceiling." When nothing matches, the examples are chosen by star rating alone (the summary counts how often). Local embeddings would fix this; that's the next step.
- **Archive_Log stores responses, not the reviews they answered.** Retrieval compares a new review to old *responses*. Storing the original review text would make matching much stronger.
- **Cold start.** A new client has no approved responses, so drafts fall back to the persona-only prompt until the owner approves a few.
- **Retention tension.** The engine deletes drafts after 30 days for privacy. Approved responses contain no customer details by rule, so keeping them longer is reasonable, but that's a policy decision for the owner, not a default.
- **Small, fictional evaluation.** 10 reviews and references written for one sample business. It shows whether the mechanism works, not how much it helps a real business.
- **The judge is the same model family as the drafter,** so it may favor its own style.
- **The copy check flags house phrases.** Next step: ignore phrases that appear in 3+ of the business's own responses, so the check only catches copied job details.
