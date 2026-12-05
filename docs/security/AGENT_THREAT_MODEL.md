# Copilot threat model

The local synthetic operator, FastAPI, SQLite and a configured classifier are separate trust boundaries. Browser input, uploaded data, saved report text and provider output are untrusted. The runtime uses typed facts from existing services. The provider receives authorized intent codes and a language code. It receives no raw question, record, source document, or report comment. Responses use structured facts and static bilingual templates.

| Threat | Control and verification |
| --- | --- |
| Direct prompt injection and credential requests | Bounded local router refuses tested instruction overrides and privileged actions. Plan validation, role checks and the tool registry still apply to any accepted input. |
| Indirect prompt injection | Report and quality tools project defined fields. A report review comment in the injection regression never enters the Copilot response or history. |
| Cross-facility/resource access | Explicit synthetic grants, backend authorization, revalidation during confirmation and before account-owned result retrieval. |
| Unauthorized writes | Confirmed draft only, one-time transaction, original human approval and supersession endpoints. |
| Untrusted provider output | Small fixed candidate set, validated output, connection and time bounds, no redirects, explicit configuration and deterministic abstention on unresolved ambiguity. |
| Fabricated or incorrect metrics | Verify metric, version, exact source scope and stored numerical evidence before response release. A forged occupancy test confirms that the answer is blocked. |
| Resource exhaustion | Bounded bodies, tool calls, active-worker leases, proposal pool, evidence previews and paginated history. Cancellation retains worker capacity until the worker exits. |
| Disclosure and audit | UUIDs and redacted metadata, role-scoped history and no persisted prompt. The local SQLite file contains bounded structured answers and remains readable and editable by a filesystem operator. |

The external adapter relies on operator-controlled HTTPS configuration and TLS. A shared deployment would require network-level egress policy, institutional identity and tenant isolation, retention, encrypted storage and independently protected audit. Deadline checks are cooperative around bounded synchronous work. Finite security cases provide evidence for the tested inputs.
