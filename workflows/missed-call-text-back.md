# Workflow spec: Missed-Call Text-Back

Built in Make.com. Four scenarios share two data stores, so every client runs through the same workflows. All IDs, phone numbers, connection references and client data have been removed from this spec.

## Data stores

| Store | Key | Purpose |
|---|---|---|
| `business_config` | Client's Twilio number | One record per client: business name, industry, tier, business hours, booking link, second-language replies on/off, owner email, active flag |
| `contacts` | Caller's phone number | Who was texted, when, and whether they replied, were followed up or opted out |
| `conversations` | Caller's phone number | Running message history so AI replies keep context |

Adding a client means adding one `business_config` record. No workflow is cloned.

## Scenario 1: Missed call handler

Trigger: Twilio call-status webhook (fires when a call ends).

| Step | Module | Logic |
|---|---|---|
| 1 | Webhook | Receives `From`, `To`, `CallStatus` from Twilio |
| 2 | Filter + Data store get | Continue only if `CallStatus != completed` (the call was missed). Look up client config by `To` |
| 3 | Filter + Data store get | Stop if the client is inactive. Look up the caller in `contacts` |
| 4 | Filter | Stop if the caller previously texted STOP |
| 5 | OpenAI (GPT-5 mini) | Draft the text. Prompt below |
| 6 | Twilio Send SMS | Send from the client's number. **Error route:** email the business owner with caller, client and time |
| 7 | Data store upsert | Save the contact with `contacted_at`, `replied=false`, `followed_up=false` |

### Prompt (client fields injected from `business_config`)

```
You are a helpful SMS assistant for {business_name}.
A customer just called and we missed their call.

Check the current time (client's local time):
- If between {hours_start}:00 and {hours_end}:00: send an urgent, friendly
  recovery text saying sorry we missed their call, we are available now,
  and include the booking link.
- Otherwise: send an after-hours message saying we are available 24/7 for
  emergencies, with the booking link for non-emergencies.

Always include this booking link: {booking_link}
Keep under 160 characters. Always start with the business name.
End with: Reply STOP to opt out.
```

## Scenario 2: SMS reply handler

Trigger: Twilio inbound-SMS webhook.

| Step | Module | Logic |
|---|---|---|
| 1 | Webhook | Receives `From`, `To`, `Body` |
| 2 | Data store get | Look up client config by `To` |
| 3 | Router | Two routes, evaluated independently |
| 3a | Route: STOP | If `upper(Body)` contains STOP, mark the contact `stopped=true`. Nothing else is sent |
| 3b | Route: reply | Otherwise, load conversation history, draft a reply, send it, append both messages to history |

### Reply prompt (abridged)

```
You represent {business_name}.
Previous conversation history: {history}
A customer just sent a new message: {Body}

Use the history for context. Never ask for information they already gave.
Answer their question if you can, and encourage them to book: {booking_link}
If they describe an emergency, say the team can respond quickly.
If the message is not in English, respond entirely in that language.
Keep under 160 characters. End with: Reply STOP to opt out.
```

## Scenario 3: Follow-up

Scheduled every 2 hours. Finds contacts texted more than 4 hours ago who have not replied, have not opted out and have not been followed up, then sends one follow-up and sets `followed_up=true`.

Time math in Make: `parseNumber(formatDate(now; "X")) - 14400` gives the Unix timestamp 4 hours ago. The search uses `number:less` against it.

## Scenario 4: Voicemail reply (Pro tier)

Trigger: Twilio voicemail transcription webhook.

| Step | Module | Logic |
|---|---|---|
| 1 | Webhook | Receives `From`, `To`, `TranscriptionText` |
| 2 | Data store get + Filter | Look up the caller; stop if they opted out |
| 3 | OpenAI (GPT-5 mini) | Write one SMS that responds to what the caller actually said in the voicemail, in the caller's language |
| 4 | Twilio Send SMS | **Error route:** alert the operator with the caller and the voicemail text |

## Design decisions

- **Opt-out is a separate router branch.** The first version ran the STOP check in line, which blocked every non-STOP message. See `lessons-learned.md`.
- **Error routes alert a human.** A failed SMS emails the business owner immediately rather than failing silently.
- **One A2P 10DLC campaign for all clients.** Registered as a direct sender, so new client numbers are added to the existing verified campaign. See `playbooks/a2p-10dlc-compliance.md`.
