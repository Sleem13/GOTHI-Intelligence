# Proposed institutional data domains

Roadmap only. The owner described a 43-page October 2026 institutional infographic covering footprint, activity and services. Its domains help frame discovery. Definitions, identifiers, reporting periods and authoritative sources need confirmation. The mapping contains no institutional values, and no source document or real data enters the PoV.

| Domain | Proposed grain and relationship | Validation and candidate stewardship |
| --- | --- | --- |
| Facility master registry | One governed facility identifier with effective dates; parent, facility type and region references | Reconcile mergers and name changes, enforce stable IDs, and agree who maintains the master registry. |
| Capacity | Facility, service or ward category, and reporting day; available and occupied counts | Define staffed or available beds, cut-off time, transfer treatment and downtime. Reconcile to the approved operations source. |
| Medical activity | Facility, service, activity category and reporting period; approved aggregate counts | Confirm visit, admission, procedure and discharge definitions. Reconcile duplicates and transfers with records stewards. |
| Waiting lists | Facility, specialty, reporting period and waiting-time band; aggregate volumes | Define starting, pausing and closing events, status and denominators. Obtain approval before any patient-level linkage. |
| Workforce | Facility, professional category and period; approved aggregate headcount or FTE | Define FTE, placements and shared posts. Agree privacy thresholds with workforce stewards. |
| Training | Program, facility, reporting period and training category | Confirm enrollment, attendance and completion counts with training stewards. Apply minimum cell-size rules if approved. |
| Research | Facility, study category or program and period; approved aggregate records | Define study lifecycle and counting unit. Keep protocols, participants and unpublished findings governed separately. |
| Service capabilities | Facility, approved service code and effective period | Confirm equipment availability versus service operation, license status and capability validation owners. |

Use the master registry to join only authorized domains. Set reporting grains and effective dates before designing ingestion. Approve the data-sharing terms, classifications, access rules, retention, quality oracles and release criteria for each domain before accessing real sources. The current application remains on its synthetic three-facility, 90-day intake contract. [Pilot prerequisites](INSTITUTIONAL_PILOT_READINESS.md)

The seven proposed version-one aggregate contracts are machine-readable in `backend/gothi/domain_contracts.py`. All require a synthetic source reference, recognized demo facility, bounded category, and valid reporting interval; additional fields are rejected. They provide structure only. No ingestion route, populated domain dataset, institutional approval or source-system metric definition is supplied. Inspect the contract with `python -c "from pydantic import TypeAdapter; from backend.gothi.domain_contracts import DomainRecord; print(TypeAdapter(DomainRecord).json_schema())"`.
