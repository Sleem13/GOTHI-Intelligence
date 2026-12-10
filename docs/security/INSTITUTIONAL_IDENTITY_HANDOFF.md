# Institutional identity integration handoff

**Decision state:** provider selection, role owners, facility grant owners, MFA policy and termination response time require institutional approval. The local synthetic release has no identity-provider connection.

| Event | Required server-side behavior for a pilot | Acceptance evidence |
|---|---|---|
| Initial registration | Allow an approved issuer and application audience, verify signature, expiry, nonce and provider-enforced MFA. Link issuer + immutable subject to one local identity. | Reject wrong issuer, wrong audience, expired credentials and missing required MFA. Verify no access after unassigned sign-in. |
| Joiner | A delegated approver assigns an explicit allowlisted application role and separately approves an effective-dated facility set. | New accounts have zero grants. Demonstrate access only to the approved synthetic facilities. |
| Mover | Atomically replace old role/grants, invalidate prior sessions and reevaluate access. | Removed facility and role are denied immediately on list, detail, report, export and Copilot routes. |
| Leaver | Verify and deduplicate the provider event, deactivate the linked identity, revoke sessions and preserve past audit attribution. | Replayed events are harmless. Old sessions and new sign-ins both fail. Verify the signed audit receipt. |
| Provider outage | Expired assertions fail closed. Recovery and any emergency account require approved custody, expiry and independent review. | Exercise outage, key rotation, revocation and recovery with a sandbox provider. |

Approve narrow group-to-role mappings with the institutional identity and data stewards. Never elevate an unrecognized group. Do not infer identity or facility from a display name or email. Require dual control for administrators and official reviewers. Reconcile active subjects and effective grants on a documented schedule. Audit decisions using opaque identifiers, excluding credentials, assertions and participant data.

The scoped synthetic release already offers local account creation, server-side role checks, explicit grants and deactivation that revokes sessions. The offline PostgreSQL import preserves attribution with inactive accounts and excludes local passwords and sessions. Provider discovery, token verification, enrollment, MFA and automated lifecycle events remain integration work. Pilot approval requires passing the table above with the approved provider.
