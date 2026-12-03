# AI Automation Portfolio

13+ years of Agile delivery and systems integration at Bank of America, UPS and Uber Freight. In 2026 I designed and built three AI products on my own, end to end. This repo documents how they work, the decisions behind them and what broke along the way.

## Projects

| Project | What it does | Stack |
|---|---|---|
| [Claim Dispute Analyzer](case-studies/01-claim-dispute-analyzer.md) | Compares two competing cost estimates on an insurance claim and writes the dispute report and supplement letter. Two AI passes: one drafts, one audits | Make.com, Claude API, web forms, Stripe |
| [Missed-Call Text-Back](case-studies/02-missed-call-text-back.md) | Texts missed callers within seconds and carries on the conversation by SMS, in the customer's language. One set of workflows serves every client. **Try it: call (469) 398-8482 and let it ring out** | Make.com, Twilio, OpenAI, A2P 10DLC |
| [Review Request Engine](case-studies/03-review-request-engine.md) | Sends personalized AI review requests after each job, with a human cancel window and compliance built in. Drafts review responses grounded in the business's own approved past replies (TF-IDF retrieval, audit-logged) | Google Apps Script, Sheets, Claude API, Python |
| [LLM Two-Pass Evaluation](https://github.com/Dev-Fola/llm-two-pass-eval) | Measures whether a second AI pass catches the first one's mistakes. Found the audit fixed costly omissions but broke correct math; moving arithmetic into code lifted fully correct reports from 80% to 92%. Compared across three models (Gemini, open-weights gpt-oss-120b, a local Llama 3B): the audit doubled the weaker model's accuracy (20% to 40%) without breaking anything. Run as a program with a [charter, RAID log, status reports and ship decision](https://github.com/Dev-Fola/llm-two-pass-eval/tree/main/program). [Live dashboard](https://llm-two-pass-eval-d2neboqdn7u9mjhqpwvgpg.streamlit.app/) | Python, Gemini API, Groq, Ollama, pytest, Streamlit, GitHub Actions, Docker |
| [Program Status Agent](https://github.com/Dev-Fola/program-status-agent) | Reads GitHub issues and milestones and writes a weekly status report and RAID log, flagging late, at-risk and blocked work. Rules in code set every status; an LLM summary is checked against them before use. Regenerated the eval program's Dec 1 (Amber) and Dec 3 (Green) reports | Python, GitHub REST API, GitHub Actions, Groq |
| [AI Agent with Tools](https://github.com/Dev-Fola/ai-agent-tools) | Answers questions about claims data by calling 3 local tools (search, claim lookup, calculator), with every call logged. 10/10 on a graded test set, including a 5-step question and a fake claim ID it refused to invent numbers for | Python, Gemini function calling, pytest |
| [Review Engine Live Demo](https://github.com/Dev-Fola/review-engine-demo) | Web app around the review-response drafter with login, admin and viewer roles, and free vs pro daily draft limits. Hashed passwords, CSRF protection, login lockout, 15 tests. [Live on Render](https://review-engine-demo.onrender.com) | Python, Flask, SQLite, Render |

## Repo map

```
case-studies/     One page per product: problem, architecture diagram, decisions
workflows/        Step-by-step specs of the production automations, plus lessons learned
code/             Apps Script source (early version of the review engine)
playbooks/        Client onboarding checklist and SMS compliance approach
```

## How I work

- **Design for many clients from the start.** One workflow plus a config record per client, never a copy per client.
- **Put AI output behind a check.** A second model pass, a human cancel window, or both.
- **Build compliance into the workflow.** Opt-outs, disclosures and data deletion are part of the flow, not a policy document.
- **Every failure alerts a human.** Each outbound step has an error route.
- **Write it down.** If a process repeats, it gets a checklist.

## Skills shown here

LLM integration (Claude and OpenAI APIs) · prompt engineering · multi-pass AI review · workflow automation (Make.com) · webhooks and REST APIs · Twilio voice and SMS · JavaScript (Google Apps Script) · multi-tenant data design · SMS and email compliance (A2P 10DLC, FTC) · runbooks and onboarding playbooks

## A note on what's here

All client data, phone numbers, keys, account IDs and branding have been removed. Product names are descriptive rather than the original brand names. The workflow specs are written from the live configurations.
