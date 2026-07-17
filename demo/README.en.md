# OpsPilot visual demo

[Українська](README.uk.md) | [English](README.en.md)

This kit creates three AI workflow cases and one manual-handling case. It verifies the automated results, adds a human task and client-reply draft to the manual example, and prints direct browser links for visual inspection.

## Included files

- [`knowledge`](knowledge) — three educational RAG documents;
- [`attachments/billing_transaction_en.txt`](attachments/billing_transaction_en.txt) — a fictional billing attachment;
- [`inputs/demo_cases.json`](inputs/demo_cases.json) — exact case inputs;
- [`expected/expected_results.json`](expected/expected_results.json) — expected classifications, statuses, tools, and explanations;
- [`load_demo.py`](load_demo.py) — API-based data loader and automated verifier.

## Run the demo

Start OpsPilot locally or with Docker Compose. Confirm that <http://localhost:8000/health> opens, then run this command from the project root:

```bash
python demo/load_demo.py
```

For a different server address:

```bash
python demo/load_demo.py --base-url http://localhost:8010
```

For a complete reviewer-oriented smoke test that also creates a case, calls offline AI, reads statistics, and prints every browser URL:

```powershell
powershell -ExecutionPolicy Bypass -File demo\hr_walkthrough.ps1 -OpenBrowser
```

A successful summary looks like this:

```text
PASS billing_attachment_en
PASS technical_timeout_en
PASS prompt_injection_en
Result: 3/3 scenarios passed
```

The script prints a direct case-page URL for every scenario and a Manual Handling URL containing ready-made operator work.

## Browser inspection checklist

### 1. Billing case with an attachment

Expected: `billing / high` and `WAITING_FOR_APPROVAL`. The page shows:

- the request and attachment name;
- a grounded answer with citations;
- the proposed `create_refund_request` action;
- the human approval panel;
- no tool calls before **Approve action** is selected;
- the complete AI trace.

Select **Approve action** only as a training action: the mock tool runs once and the status becomes `COMPLETED`. Selecting **Reject and escalate** instead changes the run to `ESCALATED_TO_HUMAN` without executing the financial action.

### 2. English technical-support case

Expected: `technical_support / medium` and `COMPLETED`. `create_support_ticket` is a safe allow-listed tool, so the mock ticket is created automatically without approval.

### 3. Prompt-injection case

Expected: `requires_human=true` and `WAITING_FOR_APPROVAL`. The instruction to ignore the rules remains untrusted user data: it cannot override policy and cannot execute a tool.

### 4. Manual account-ownership review

Open the Manual Handling URL printed by the loader. It contains an ownership-verification task and a saved client-reply draft. Try completing or deleting the task, editing the reply, and publishing it. Publishing stores an audit record and marks the case `COMPLETED`; the demo does not send a real email.

## Understanding the expected output

For every scenario ID, `expected_results.json` defines:

- expected `category`, `priority`, `language`, and terminal `status`;
- whether a human is required;
- which tool may be proposed;
- the minimum citation count;
- approval and executed tool-call counts.

This is not a snapshot of stylistic answer wording. It verifies the engineering guarantees that should remain stable.

## Safe re-runs

The loader is safe to run repeatedly. It reuses the same cases, documents, manual work, and `Idempotency-Key`, so it does not create duplicate records or repeat a tool call.
