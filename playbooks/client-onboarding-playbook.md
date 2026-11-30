# Client onboarding playbook: Missed-Call Text-Back

The goal is a client live the same day, with no custom build work. Every step is repeatable, so anyone following this list gets the same result.

## Before kickoff

- [ ] NDA signed
- [ ] Setup invoice sent and paid
- [ ] Client completes the intake form: business name, industry, business hours, booking link, owner email, second-language replies on or off, plan tier
- [ ] Monthly subscription link sent and activated

## Provisioning

- [ ] Buy a local phone number for the client in Twilio
- [ ] Add the number to the existing verified A2P 10DLC campaign (no new registration needed; see `a2p-10dlc-compliance.md`)
- [ ] Configure the number:
  - Voice: point to a TwiML Bin containing a pause
  - Call-status webhook → Scenario 1 (missed call handler)
  - Incoming SMS webhook → Scenario 2 (reply handler)
  - Voicemail transcription webhook → Scenario 4 (Pro tier only)
- [ ] Add one `business_config` record, keyed on the new number, from the intake form

## Client-side setup

- [ ] Client turns on conditional call forwarding (forward when busy or unanswered) from their main line to the new number
- [ ] Walk them through what customers will receive and how STOP works

## Test and go live

- [ ] Call the client's main line and let it ring out. Confirm the missed-call text arrives within seconds and starts with their business name
- [ ] Reply to the text. Confirm the AI response uses conversation context
- [ ] Reply STOP. Confirm the contact is marked opted out and receives nothing further
- [ ] After hours: confirm the after-hours version of the message is sent
- [ ] Second language (if enabled): reply in that language and confirm the response matches
- [ ] Mark the client `active = true`. Live.

## Troubleshooting

| Symptom | Check first |
|---|---|
| No text after a missed call | Is the call-status webhook set on the number? Is the client record `active`? |
| Text sent from the wrong business name | Is the `business_config` key the exact E.164 number (+1…)? |
| Replies not answered | Is the incoming-SMS webhook set? Did the customer previously text STOP? |
| Carrier rejects messages | Is the number attached to the verified campaign? |
