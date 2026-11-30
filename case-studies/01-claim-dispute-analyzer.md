# Case study: Claim Dispute Analyzer

**AI that compares a contractor's estimate with an insurance adjuster's estimate and writes the dispute documents.**

## The problem

When an insurance adjuster's estimate comes in lower than a contractor's, the contractor has to find every line-item difference, cite the industry standard that supports their number, and write a formal supplement request. That's hours of skilled work per claim, and small contractors often don't have someone who can do it well.

## What I built

A contractor uploads both estimates as PDFs. Minutes later they get two documents by email:

1. **Discrepancy Breakdown Report:** every difference between the two estimates, with figures taken only from the documents
2. **Supplement Request Letter:** a formal letter to the carrier requesting the missing amounts, citing industry standards

It covers four industry verticals, each with its own expert prompt, running across 16 automated workflows.

## Architecture

```mermaid
flowchart LR
    A[Customer uploads 2 PDFs<br/>web form] --> B[Webhook<br/>Make.com]
    B --> C{Account check<br/>data store}
    C -- no access --> R[Log rejection<br/>+ upgrade email]
    C -- active, claims left --> D[Claude pass 1<br/>Draft both documents]
    D --> E[Claude pass 2<br/>Audit and correct]
    E --> F[Branded HTML report<br/>emailed to customer]
    F --> G[Decrement claims<br/>+ low-balance notice]
    D -. error .-> X[Alert operator]
    E -. error .-> X
    F -. error .-> X
```

## Key decisions

- **Two AI passes instead of one.** The first model drafts; a second, separate call audits the draft for math errors, wrong citations, unsupported claims and AI-sounding language before anything reaches a customer. This doubles the cost per claim, which is worth it when the output goes to an insurance adjuster. (I see this as a basic form of AI governance: don't let a model grade its own work.)
- **Strict placeholder rule.** The model may only use figures found in the documents. Anything missing becomes `[PLEASE INSERT]` rather than a guess.
- **Access control in the workflow.** Plan tier, status and remaining claims are checked before any API call, so unpaid usage never costs money. Rejections are logged with a reason.
- **Every failure alerts a human.** Each API call and email step has its own error route.

## Stack

Make.com · Claude API (direct HTTP, PDFs as document inputs) · web forms · Make data stores · Stripe · HTML email · five-page marketing site with structured data and published sample reports

## Status

Built and tested end to end across all four industries. Not yet launched with paying customers.

**Detail:** [`workflows/claim-dispute-analyzer.md`](../workflows/claim-dispute-analyzer.md)
