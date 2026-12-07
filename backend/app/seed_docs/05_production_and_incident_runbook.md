# Production Architecture & Incident Response Runbook

**Document Owner:** Platform Engineering & SRE
**Effective Date:** January 20, 2026
**Classification:** Confidential — Engineering Department Only

## 1. Incident Severity Definitions & SLAs

Northstar Platform SRE classifies production incidents into four severity tiers:

- **SEV-1 (Critical Outage):** Complete loss of telemetry ingestion or plant control dashboards across 2+ customer sites, or confirmed data integrity corruption. **Pager acknowledgment SLA: 10 minutes.** Customer status updates every 30 minutes.
- **SEV-2 (Major Degradation):** Elevated API latency (> 2,500 ms p95) or delayed telemetry (> 5 minutes lag) impacting a single enterprise tenant. **Acknowledgment SLA: 30 minutes.**
- **SEV-3 (Minor Issue):** Non-blocking UI defects or batch reporting delays with a documented workaround. **Acknowledgment SLA: 4 business hours.**
- **SEV-4 (Low):** Cosmetic bugs or internal tooling degradation tracked in standard sprint backlogs.

## 2. PostgreSQL Primary Failover Procedure

Our production telemetry cluster runs PostgreSQL 16 with synchronous streaming replication managed by Patroni across 3 availability zones (`us-east-1a`, `1b`, `1c`).

1. Verify primary health and replication lag via `patronictl -c /etc/patroni.yml list`.
2. Confirm candidate standby has `Lag in MB = 0` before initiating a manual switchover.
3. Execute controlled switchover: `patronictl switchover northstar-prod --candidate pg-node-02 --force`.
4. Verify PgBouncer connection pool re-routing and check `pg_stat_replication` on the newly promoted primary.
5. Never disable `synchronous_commit` in production without explicit VP Engineering authorization.

## 3. Kubernetes Deployment Rollback

If an application release increases HTTP 5xx error rates above **1.0%** for 3 consecutive minutes, the on-call engineer must immediately roll back before investigating root cause:

- Inspect rollout history: `kubectl rollout history deployment/telemetry-api -n prod`
- Execute immediate rollback: `kubectl rollout undo deployment/telemetry-api -n prod`
- Confirm pod readiness and verify error rate returns below 0.1% in Grafana within 5 minutes.

## 4. Blameless Post-Mortem & Maintenance Windows

Every SEV-1 and SEV-2 incident requires a written blameless post-mortem published in Engineering Confluence within **48 hours of resolution**, containing a precise timeline, root cause analysis (5 Whys), and tracked preventive Jira actions with assigned owners.

Standard production maintenance windows occur **Sundays between 02:00 and 04:00 UTC** with at least 72 hours advance customer notice.
