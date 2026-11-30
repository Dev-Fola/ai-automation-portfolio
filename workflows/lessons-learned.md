# Lessons learned: debugging production automations

Notes I kept while building and fixing these systems. Each one cost real debugging time.

## 1. The opt-out check that blocked every message

**Symptom:** the SMS reply workflow stopped answering customers.

**Cause:** the first version was a straight line, and the STOP filter sat in the middle of it. A filter in Make ends the run when it fails, so every message that wasn't STOP was dropped, which was nearly all of them.

**Fix:** split it into a router with two independent branches: one for STOP (record the opt-out, send nothing) and one for everything else.

**Lesson:** compliance checks should branch, not gate, unless gating is what you actually want.

## 2. A config pushed through the API looked right and was still broken

**Symptom:** after updating the router through Make's API, the scenario was flagged `isinvalid: true` with a `BundleValidationError`, even though the JSON matched a working blueprint key for key.

**Fix:** deleted the router and rebuilt it in the Make UI, which generates the correct internal schema.

**Lesson:** when a platform's editor and its API disagree, trust the editor. I stopped pushing router changes through the API after this.

## 3. A dropdown value that was never validated

**Symptom:** after fix #2, the AI branch failed the first time it ran.

**Cause:** the AI model field had been set through the API to a value the dropdown never offered. It sat there unnoticed because that branch had never executed.

**Fix:** reselected the model from the real dropdown.

**Lesson:** a field set through the API isn't verified until its code path actually runs. Test every branch, not just the happy path.

## 4. Smaller rules that saved time

- Pull the live configuration before changing anything. Never edit from memory.
- Change only the modules tied to the confirmed fix.
- Make data stores return everything as text, so compare `"0"` with text operators, not numeric ones.
- Anthropic responses are 1-indexed in Make mappings (`content[1].text`).
- Every outbound step gets an error route that alerts a human. Silent failures are worse than loud ones.

## What I'd improve next

- **Language detection on the first text.** The first missed-call text uses a per-client language setting, because there's no message to detect a language from yet. An area-code guess isn't reliable. Better: send a short bilingual first message, then match whatever language the customer replies in, which the reply handler already does.
- **Move from no-code to code** once volume justifies it, for version control, automated tests and cheaper runs at scale.
