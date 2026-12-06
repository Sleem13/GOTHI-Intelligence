# Synthetic facility registry

Version 1 defines DEMO-A, DEMO-B and DEMO-C in `backend/gothi/facility_registry.py`. The Arabic and English names, broad regions and exercise coordinates are synthetic. The source is `synthetic-registry-v1`. Unknown governorates and facility types remain null. GET /v1/command/catalog returns records for the authenticated actor's grants.

A future institutional import requires an approved source, stable registry identifiers, source date and version, coordinate verification, handling of superseded records and steward sign-off. Keep institutional identifiers separate from the DEMO namespace. No institutional reference document is bundled.

The v1 source date is 2026-12-06, the date of the repository fixture revision. The steward label identifies fixture maintainers only. Each export carries the source date, steward, version and verification status. Coordinates must be finite within valid latitude and longitude bounds. A full registry requires each intake facility exactly once. Null classifications remain unresolved.
