# Case study: Missed-Call Text-Back

**When a service business misses a call, the caller gets a personalized AI text within seconds, and the conversation continues by text.**

## The problem

For a service business, a missed call is often a lost job, because the caller dials the next company on the list. Small businesses can't answer every call, especially after hours.

## What I built

- A missed call triggers an AI-written text in seconds, starting with the business name, with a booking link, and with different wording during business hours and after hours.
- Replies get AI answers that use the full conversation history and switch languages to match the customer.
- Pro tier: voicemails are transcribed and answered with a text that responds to what the caller actually said.
- Customers who don't reply get one follow-up after 4 hours.
- STOP is honored immediately and permanently.

## Architecture

```mermaid
flowchart TB
    subgraph Twilio
      T1[Call ends]
      T2[Inbound SMS]
      T3[Voicemail transcribed]
    end
    T1 --> S1[S1 Missed call handler]
    T2 --> S2[S2 Reply handler]
    T3 --> S4[S4 Voicemail reply]
    CRON[Every 2 hours] --> S3[S3 Follow-up]
    CFG[(business_config<br/>keyed by client number)]
    CON[(contacts)]
    HIS[(conversations)]
    S1 --> CFG
    S2 --> CFG
    S1 --> CON
    S2 --> CON
    S2 --> HIS
    S3 --> CON
    S4 --> CON
    S1 --> AI[GPT-5 mini]
    S2 --> AI
    S4 --> AI
    AI --> SMS[Twilio SMS out]
```

## Key decisions

- **Multi-tenant from day one.** Every client runs through the same four workflows. Each one looks up the client's settings by the phone number that was called. Adding a client is one data record, not a cloned workflow, so maintenance stays flat as clients grow.
- **One carrier registration for everyone.** Registered as a direct sender under a single verified A2P 10DLC campaign, so new client numbers go live without waiting on carrier approval.
- **Compliance in the design, not added later.** Opt-out language in every message, a dedicated STOP branch, and an opt-out check before any message is generated.
- **Event-driven where speed matters, scheduled where it doesn't.** The first text fires off a webhook the moment the call ends. Follow-ups run on a 2-hour schedule.

## What went wrong and how I fixed it

The reply handler once silently dropped almost every message, because the STOP check sat in line and ended the run for anything that wasn't STOP. I rebuilt it as two independent router branches. Full write-up in [`lessons-learned.md`](../workflows/lessons-learned.md).

## Stack

Make.com · Twilio (voice webhooks, SMS, voicemail transcription, A2P 10DLC) · OpenAI GPT-5 mini · Make data stores · Gmail for error alerts · Stripe

## Status

Built, multi-client ready and tested end to end with live AI replies. Not yet launched with paying customers.

**Detail:** [`workflows/missed-call-text-back.md`](../workflows/missed-call-text-back.md) · [`playbooks/`](../playbooks/)
