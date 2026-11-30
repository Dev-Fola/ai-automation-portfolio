# Workflow spec: Claim Dispute Analyzer

Built in Make.com with the Claude API called over HTTP. One processing scenario per industry vertical, fed by 12 intake scenarios. This spec shows one vertical's engine; the others differ only in their expert prompts. All IDs, keys, links and brand details have been removed.

## Data stores

| Store | Key | Purpose |
|---|---|---|
| `customers` | Email | Plan tier, industry, claims remaining, status, payment customer ID |
| `rejected_submissions` | Timestamp | Audit log of submissions that were turned away and why |

## Flow

Trigger: webhook from a web intake form. The customer uploads two PDFs: their own estimate and the insurance adjuster's estimate.

| Step | Module | Logic |
|---|---|---|
| 1 | Webhook | Receives form fields. Email is `fields[1]`, the two PDFs are `fields[5]` and `fields[6]` |
| 2 | Data store get | Look up the customer by email. **Error route:** email the submitter "account not found" |
| 3 | Router | Two routes |
| 3a | Route: valid | `status = active` AND `claims_remaining > 0` |
| 3b | Route: rejected | Inactive OR no claims left: log the rejection with a reason, email an upgrade link |

### Valid route

| Step | Module | Logic |
|---|---|---|
| 4 | HTTP → Claude API (pass 1: draft) | Both PDFs sent as document inputs. Produces a discrepancy breakdown report and a supplement request letter. **Error route:** alert the operator |
| 5 | HTTP → Claude API (pass 2: audit) | A second call peer-reviews the draft and returns corrected final versions as clean HTML. **Error route:** alert the operator |
| 6 | Email | Branded HTML report to the customer with plan status bar. **Error route:** alert the operator |
| 7 | Filter + Email | If a bundle customer is down to their last claim, send an upgrade notice |
| 8 | Data store upsert | Decrement `claims_remaining` (unlimited plans stay unlimited) |

## The two-pass design

**Pass 1, drafter** (abridged):

```
You are a senior insurance claims consultant for {industry}. Produce two documents: DOCUMENT 1 (Discrepancy Breakdown
Report) and DOCUMENT 2 (Formal Supplement Request Letter).
Use only figures from the documents. Write [PLEASE INSERT] for missing
fields. Full output, no truncation.
```

**Pass 2, auditor** (abridged):

```
You are a senior {industry} claims auditor. Peer-review this
draft and return corrected final versions of DOCUMENT 1 and DOCUMENT 2 only.
Output clean HTML using only: h2, h3, p, table, thead, tbody, tr, th, td,
ul, li, strong, em, br.

{escaped pass-1 output}

Fix: math errors, citations of the industry's standards and pricing
guidelines, AI fingerprints, placeholder discipline, completeness.
```

Why two passes: a single pass occasionally produced arithmetic errors and cited the wrong standard. A separate audit call with a narrower job catches those before anything reaches a customer. It doubles the API cost per claim, which is worth it when the output goes to an insurance adjuster.

## Implementation notes

- Pass 1 output is escaped before being embedded in pass 2's JSON body: `replace(replace(replace(text; "\"; "\\"); """; "\""); newline; "\n")`.
- Anthropic responses are 1-indexed when mapped in Make (`content[1].text`).
- `max_tokens: 8000` and a 300-second timeout, because full reports are long.
- Scenario throughput is capped at 1 run per minute to stay within API rate limits.
