# Threat model

## Assets

- customer and employee request data;
- knowledge documents;
- LLM/API credentials;
- approval decisions;
- integrity of external actions and audit logs.

## Trust boundaries

1. User text is untrusted.
2. Uploaded documents are untrusted reference content, even when retrieval ranks them highly.
3. LLM output is untrusted until Pydantic and policy validation succeed.
4. A tool proposal is not authorization.
5. Mock integrations represent an external-system boundary.

## Main threats and controls

| Threat | Control in MVP | Remaining risk |
|---|---|---|
| Prompt injection in user text | system/data separation, detection test, deterministic approval policy | detection patterns are not a complete classifier |
| Injection in knowledge document | context marked untrusted; prompt forbids instructions from documents | real providers still need adversarial evaluation |
| Arbitrary tool/code execution | fixed registry and literal tool names | registry changes require code review |
| Financial action without consent | `create_refund_request` always requires pending approval | authentication/RBAC is not implemented |
| Duplicate external action | unique tool-call idempotency key | real provider must honor an idempotency key too |
| Secret leakage | `.env`, `SecretStr`, no raw upstream errors in audit | deployment platform must secure environment variables |
| Oversized/malicious upload | type and byte limit, PDF parser boundary | no malware scanning or OCR sandbox |
| Hallucinated answer | context threshold, citations, insufficient-context fallback | sparse retrieval can miss semantic matches |
| Sensitive logging | audit stores text length for workflow input | case description remains in the application database |

## Production requirements not claimed

Before an internet-facing deployment, add OIDC authentication, role-based permissions, encrypted object storage, retention policies, rate limits, CSRF protection for browser forms, malware scanning, tenant isolation and provider-specific idempotency guarantees.

