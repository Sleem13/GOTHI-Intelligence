# Sprint 3 agent architecture

The owner approved Sprint 2 at `190ffbc5c2712857a23238270d6ec836d1e2be45` for the synthetic PoV. GitHub integrated it into `develop` as `9c9da20360a92b345dcb1955ad4dbab4e606cf37` with both parent histories. [Owner sign-off and merge](https://github.com/Sleem13/GOTHI-Intelligence/pull/1) · [Integrated CI](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47537664648)

## Incremental delivery

1. Add a typed Python runtime, validated plans and a fixed registry of domain tools. Persist versioned execution metadata in an additive SQLite migration.
2. Keep server-side role and synthetic facility grants authoritative. Apply both before reading data, and again before returning historical results or confirming a draft.
3. Reuse deterministic domain calculations. Verify displayed values, data lineage, scope and definition versions against the same persisted source before composing the result. Keep reports in the Sprint 2 approval workflow.
4. Add RTL Copilot and control center views. Exercise the feature through the real local API and evaluate bilingual routing, refusals, evidence and concurrency using synthetic gold data.
5. Keep deterministic operation as the default. Optional provider selection is a classification hint bounded by the same plan registry and receives only allowlisted intent signals.

Python protocols and Pydantic support a small fixed plan and allow validation at each boundary. A graph framework such as LangGraph provides durable orchestration primitives for larger stateful graphs. This sprint uses the existing SQLite store and fixed routes and has no measured need for another orchestration dependency. [Python typing](https://docs.python.org/3.12/library/typing.html) · [Pydantic models](https://docs.pydantic.dev/latest/concepts/models/) · [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview)

## Acceptance order

- First exercise a deterministic weighted occupancy answer with a frozen independent denominator, an explicit period and exact source lines.
- Then exercise actor and facility restrictions, invalid plans, unsupported instructions and the explicit draft confirmation.
- Finally run the bilingual corpus, isolated CPU scale fixture, real browser flow, full regression suite and two independent review passes.
