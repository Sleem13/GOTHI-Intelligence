# Agent runtime

`Question`, `Selection`, `Plan`, `Fact`, `Reference` and `Execution` define the HTTP and execution contracts. The registry binds each intent to a versioned agent and ordered tuple of permitted tools. A tool declares role access, read/write classification, timeout and handler. No HTTP field accepts a plan or a tool name. The reporting draft step runs only through a separate confirmation route.

The FastAPI session boundary authenticates the actor and checks CSRF on writes. The runtime persists a queued job, derives a plan, checks actor and facility scope at the tool boundary, verifies typed output against persisted records and emits bilingual templates. Numerical verification recomputes the selected scope's integer sums, weighted occupancy, coverage and last-day values from authorized source rows. Each visible group has a run, source, period, facility set, definition version and line references. Approved snapshots carry their report version and digest. Definition and validation lookups are rechecked server-side. Unsupported language or evidence can result in abstention.

| Boundary | Limit |
| --- | --- |
| JSON/request body | 4,096 bytes with a 3-second receive window |
| User question | 480 characters |
| Active workload | Four jobs globally, two per actor |
| Plan | At most three tool calls with a fixed sequence |
| Worker | Eight-second execution acceptance budget with cancellation checkpoints |
| Each tool and verifier | Two-second acceptance budget |
| Provider calls | At most two attempts of 0.9 seconds each, 4 KiB response |
| Pending confirmations | Five minutes, three per actor and 16 across the app |
| Evidence previews | First 40 rows, issues, gaps or alerts per section, with truncation indicated |
| Catalog | 40 recent scope-authorized runs or report versions per collection |
| History | 20 per page by default, maximum 40 |

A durable lease separates visible cancellation from worker capacity. A worker remains counted until it exits. A stale worker lease is recovered after its expiry and grace period. SQLite locks and already running synchronous reads make these deadlines cooperative. Queue state and outcome persist, while an interrupted job eventually expires instead of replaying the original question. Application records carry actor, execution and correlation IDs, agent/tool versions, provider classification mode, durations and outcomes. Stored history omits raw questions, provider payloads, credentials, review comments and reasoning traces.

SQLite migration v3 adds agent grants and execution tables. Draft creation and confirmation consumption share a write transaction with the existing Sprint 2 report service. Prior run and report tables remain readable.

## Optional provider

The release API and demo launcher always select the bilingual deterministic router. Legacy provider environment settings cannot activate the experimental adapter. The adapter remains for explicit diagnostics and injected tests. It receives fixed intent signals and language without the question. It cannot distinguish two requests with the same signals and opposite priorities. In injected tests, malformed or unavailable providers fall back to deterministic abstention on ambiguity. Any future integration requires a reviewed input contract and separate privacy approval. [Threat model](../security/AGENT_THREAT_MODEL.md) · [Evaluation limits](../evaluation/EVALUATION_LIMITATIONS.md)
