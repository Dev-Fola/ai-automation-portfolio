# Case study: Review Request Engine

**After a job is done, the customer gets a personalized AI-written review request, with compliance controls built in.**

## The problem

Service businesses live on online reviews, but asking for them is inconsistent: technicians forget, and generic requests get ignored. The common workaround, steering only happy customers to public reviews, violates FTC rules.

## What I built

A complete product on Google Apps Script and Google Sheets with no other infrastructure:

1. A technician submits the finished job through a Google Form (or a QR code on their phone).
2. Claude writes a personalized request in the business's industry voice.
3. The business owner gets a preview and has **2 hours to cancel** before it sends automatically.
4. The customer chooses a public review or private feedback. Both options are always shown.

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

## Code

[`code/review-request-engine/Main_Controller.gs`](../code/review-request-engine/Main_Controller.gs) is the early version (v1): database bootstrap, persona seeding, the send loop, the neutral email template, consent logging, the Claude call and the PII shredder. The production version added the cancel window, caps, white-labeling and cloning described above.

## Stack

Google Apps Script (JavaScript) · Google Sheets as the database · Claude API · Gmail · Google Forms · time-based triggers · web app endpoint for the landing page and cancel links

## Status

Built and deployed with all scheduled triggers active and tests passing. Not yet launched with paying customers.
