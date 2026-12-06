# CIRCUIT Publication Checklist

**Current status: BLOCKED.** These materials are prepared for review only. No publication or deployment is authorized or performed by this checklist.

## Product and claims

- [ ] Obtain explicit owner approval for the target environment and publication.
- [ ] Keep the research/demo and not-production-ready boundary visible.
- [ ] Remove or substantiate any industrial, accuracy, safety, or causal claims.
- [ ] Publish only synthetic fixtures or data with verified license and permission.
- [ ] Complete evaluation on an accessible, legally authorized real dataset.

## Security and privacy

- [ ] Add and independently review authentication and authorization.
- [ ] Define least-privilege roles, session security, CSRF protections, rate limits, and abuse controls.
- [ ] Review CORS, proxy headers, upload validation, file storage, report downloads, and API error leakage.
- [ ] Complete threat modeling, security testing, privacy/data-retention review, and incident-response planning.
- [ ] Perform dependency vulnerability and license audits.
- [ ] Confirm secrets are managed outside source/config artifacts; rotate any exposed credentials.

## Reliability and data

- [ ] Verify production DB choice, schema migration and rollback strategy, indexes, backup/restore, encryption, retention, and deletion policy.
- [ ] Verify filesystem/object storage consistency for CSVs and reports.
- [ ] Test concurrency, load, timeouts, failure recovery, monitoring, and alerting.
- [ ] Run end-to-end browser tests against a separate staging environment, including data writes and refresh persistence.
- [ ] Verify API proxy, frontend asset version, backend health, and persistent volumes in the actual deployment platform.
- [ ] Obtain domain-expert review of detector and RCA behavior before making operational claims.

## Release controls

- [ ] Pin and audit dependencies; ensure lockfiles and reproducible build.
- [ ] Build/test in CI with network and database isolation.
- [ ] Document supported configuration, limits, and operational procedures.
- [ ] Review accessibility, data-source attributions, licenses, and third-party notices.
- [ ] Approve a versioned release and rollback plan.
- [ ] Obtain explicit approval before deploying or modifying the Emergent preview or any public service.

## Current evidence

- Isolated backend suite: 48 passed, 1 quarantined legacy module skipped.
- Frontend typecheck and production build: passed.
- Read-only preview API health: failed by timeout; active backend/data persistence could not be verified.
- Real industrial dataset evaluation: blocked.
- Production security review, publication, and deployment: not performed.
