# Case study: Review Request Engine

**After a job is done, the customer gets a personalized AI-written review request, with compliance controls built in. When reviews come in, the engine drafts public responses grounded in the business's own past replies.**

## The problem

Service businesses live on online reviews, but asking for them is inconsistent: technicians forget, and generic requests get ignored. The common workaround, steering only happy customers to public reviews, violates FTC rules.

## What I built

A complete product on Google Apps Script and Google Sheets with no other infrastructure:

1. A technician submits the finished job through a Google Form (or a QR code on their phone).
2. Claude writes a personalized request in the business's industry voice.
3. The business owner gets a preview and has **2 hours to cancel** before it sends automatically.
4. The customer chooses a public review or private feedback. Both options are always shown.
5. When a review comes in, Claude drafts a public response for the owner to approve, grounded in that business's own approved past responses (see below).

## Architecture

```mermaid
flowchart LR
    F[Tech submits job<br/>Google Form] --> J[(Jobs sheet<br/>status Ready)]
    J --> S1[Hourly trigger<br/>cap check + 30-day dedup]
    S1 --> AI[Claude API<br/>persona-based draft]
    AI --> P[Preview to owner<br/>with Cancel link]
    P --> W{2-hour window}
    W -- cancelled --> C[Status Cancelled]
    W -- not cancelled --> S2[30-min trigger<br/>auto-send]
    S2 --> L[Customer landing page<br/>public OR private, both shown]
    N[Nightly trigger] --> SH[Delete customer email<br/>+ drafts after 30 days]
```

## Key decisions

- **Human in the loop by default.** The 2-hour cancel window gives the owner control without making them approve every email.
- **Compliance built in:** neutral routing (no review gating), AI disclosure in every email, a "never name staff" rule in every prompt, unsubscribe in every email, no repeat request within 30 days, and automatic deletion of customer data after 30 days.
- **Usage caps in three layers:** clients per account, jobs per month, and a per-day circuit breaker, with locking to prevent race conditions between triggers.
- **White-label for agencies.** A clone function copies the whole system (sheet plus script) for each agency partner, applies their branding and rolls back automatically if any step fails.
- **Industry personas live in a sheet, not in code**, so adding an industry is a new row, not a deploy.

## Grounding responses in the business's own voice (retrieval)

**What changed.** Before, every response draft came from the same persona prompt, so a roofer in Plano and a roofer in Tulsa got similar generic replies. Now, before drafting, the engine:

1. Pulls that client's **owner-approved** past responses from `Archive_Log` (pending and rejected drafts are skipped, and the AI-disclosure footer is stripped).
2. Finds the **3 most similar** to the new review using TF-IDF keyword matching, preferring responses to reviews with the same star level, so a complaint is answered in the voice the business uses for complaints.
3. Adds them to the prompt as voice examples, with an instruction not to copy their sentences or details.
4. Logs which past responses grounded each draft, with similarity scores, in a new `Retrieved_Job_IDs` column, so any draft can be traced back to its examples.

```mermaid
flowchart LR
    R[New review] --> Q[Match against approved<br/>past responses, same client]
    Q --> K[Top 3 examples]
    K --> D[Claude draft]
    K --> L[Retrieved_Job_IDs log]
    D --> O[Owner approves<br/>before posting]
    O --> A[(Archive_Log)]
    A --> Q
```

Approved responses feed back into the archive, so the voice examples improve as the owner approves more replies.

**What it did in testing.** On 10 fictional reviews for a sample roofing business (free Gemini model, one run):

| | Without retrieval | With retrieval |
|---|---|---|
| Passed every hard rule | 60% | 80% |
| Voice match to a held-out reference (chrF) | 43.4 | 61.5 |
| Blind judge preferred it (both orders agree) | 0 of 10 | 10 of 10 |

The grounded drafts picked up the business's habits, like its sign-off and asking unhappy customers to call the office. But 8 of 10 reused the business's recurring phrases word for word, and both versions still pushed SEO phrases into replies where they didn't fit. Full results, every draft and the retrieval log are in [`code/review-request-engine/retrieval/`](../code/review-request-engine/retrieval/).

**Honest limits.**
- **Keyword-level matching, not semantic yet.** "Drips" doesn't match "drip," and "leak" doesn't match "water coming through the ceiling." In 4 of 30 retrievals nothing matched and examples were chosen by star rating alone. Local embeddings are the next step.
- **Archive_Log stores responses, not the reviews they answered,** so a new review is compared to old responses. Storing review text would make matching stronger.
- **Cold start:** a new client has no approved responses until the owner approves a few.
- **Small, fictional test:** 10 reviews for one sample business. It shows the mechanism works, not how much it helps a real business.

## Code

[`code/review-request-engine/Main_Controller.gs`](../code/review-request-engine/Main_Controller.gs) is the early version (v1): database bootstrap, persona seeding, the send loop, the neutral email template, consent logging, the Claude call and the PII shredder, now with the retrieval step added to the response drafter. The production version added the cancel window, caps, white-labeling and cloning described above.

[`code/review-request-engine/retrieval/`](../code/review-request-engine/retrieval/) has the Python version of retrieval, the evaluation and 15 tests, including one that checks the Python and Apps Script versions retrieve identical results.

## Stack

Google Apps Script (JavaScript) · Google Sheets as the database · Claude API · Gmail · Google Forms · time-based triggers · web app endpoint for the landing page and cancel links · Python (retrieval, evaluation, pytest) · TF-IDF retrieval, no paid services

## Status

Built and tested, not yet in production with paying customers. The retrieval step is built and tested on fictional sample data.
