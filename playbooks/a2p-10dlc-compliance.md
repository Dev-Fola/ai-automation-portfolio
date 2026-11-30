# A2P 10DLC compliance for business texting

US carriers require businesses that text customers from standard 10-digit numbers to register a brand and a messaging campaign (A2P 10DLC, short for application-to-person messaging over 10-digit long codes). Unregistered traffic gets filtered or blocked. Nothing in the text-back product could go live until this was approved.

## Structural decision: direct sender, one campaign

There were two ways to register:

| Option | What it means | Trade-off |
|---|---|---|
| ISV (software vendor) | Register each client as its own brand and campaign | Separate approval for every client, which slows onboarding |
| **Direct sender** (chosen) | The platform registers once; client numbers attach to that campaign | One approval covers every client, so onboarding is same-day |

The campaign was approved. New client numbers are added to it with no further review.

## Message rules built into every workflow

| Requirement | How it's handled |
|---|---|
| Opt-out in every message | Every AI prompt ends with "Reply STOP to opt out." |
| Honor STOP immediately | The reply handler has a dedicated STOP branch that marks the contact opted out |
| Never text an opted-out number | Every outbound workflow checks the opt-out flag before generating a message |
| Identify the sender | Every message starts with the business name |
| Message tied to a real interaction | Texts go only to people who just called that business |
| Length | Kept under 160 characters to stay one SMS segment |

## Related controls in the review request engine (email)

- Neutral routing: customers always see both "public review" and "private feedback" options. Ratings only change emphasis and never hide the negative path, which keeps it compliant with FTC rules against review gating.
- AI disclosure in every AI-drafted email.
- Unsubscribe in every email, permanently suppressing that address.
- Customer email and AI drafts automatically deleted after 30 days.
- No repeat request to the same customer within 30 days.
