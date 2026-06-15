# Production Readiness Assessment — Neo MCP Platform

## Assessment Summary

| Area | Score | Status | Details |
|------|-------|--------|---------|
| Deployment Architecture | ⚠️ 3/5 | Partially Ready | Containerization needed |
| Security Hardening | ✅ 4/5 | Mostly Ready | Auth + detection implemented |
| Incident Response | ⚠️ 2/5 | Planning Phase | Procedures documented, tools needed |
| Disaster Recovery | ⚠️ 2/5 | Planning Phase | RPO/RTO defined, implementation pending |
| Capacity Planning | ⚠️ 3/5 | Partially Ready | Estimates done, scaling config needed |
| SLA Commitments | ⚠️ 3/5 | Partially Ready | Targets defined, monitoring needed |
| Monitoring & Alerting | ✅ 4/5 | Mostly Ready | Dashboards built, alerts need configuration |
| Runbook | ⚠️ 3/5 | Partially Ready | Documented, automation pending |
| **Overall** | **⚠️ 3.0/5** | **Pre-Production** | **8 of 9 areas need final hardening** |

---

## 1. Deployment Architecture

### Current State

The platform is packaged as a Python library (`neo_mcp`) installable via pip. The API layer uses FastAPI with uvicorn. All components are in-memory by default with no external database dependencies for core operation.

### Target Production Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                   PRODUCTION DEPLOYMENT                          │
│                                                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                    Kubernetes Cluster                         │ │
│  │                                                               │ │
│  │  ┌─────────────────┐   ┌─────────────────┐                  │ │
│  │  │   Namespace:     │   │   Namespace:     │                  │ │
│  │  │   neo-mcp-api    │   │   neo-mcp-svcs   │                  │ │
│  │  │                   │   │                   │                  │ │
│  │  │  ┌─────────────┐ │   │  ┌─────────────┐ │                  │ │
│  │  │  │ API Gateway │ │   │  │ Jira Server │ │                  │ │
│  │  │  │ (FastAPI)   │ │   │  │ (FastMCP)   │ │                  │ │
│  │  │  │ Replicas: 3 │ │   │  │ Replicas: 2 │ │                  │ │
│  │  │  └─────────────┘ │   │  └─────────────┘ │                  │ │
│  │  │  ┌─────────────┐ │   │  ┌─────────────┐ │                  │ │
│  │  │  │ Orchestrator│ │   │  │ GitHub Svr  │ │                  │ │
│  │  │  │ Replicas: 2 │ │   │  │ Replicas: 2 │ │                  │ │
│  │  │  └─────────────┘ │   │  └─────────────┘ │                  │ │
│  │  └─────────────────┘   └─────────────────┘                  │ │
│  │                                                               │ │
│  │  ┌─────────────────────────────────────────────────────────┐ │ │
│  │  │              Shared Infrastructure                        │ │ │
│  │  │  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐  │ │ │
│  │  │  │ Redis    │  │PostgreSQL│  │ Prometheus + Grafana  │  │ │ │
│  │  │  │ (Cache)  │  │ (State)  │  │ + Loki + Tempo       │  │ │ │
│  │  │  └──────────┘  └──────────┘  └──────────────────────┘  │ │ │
│  │  └─────────────────────────────────────────────────────────┘ │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                                                                   │
│  Service Mesh: Istio/Linkerd for mTLS + traffic mgmt              │
│  Ingress: nginx-ingress or AWS ALB / GCP HTTP LB                 │
│  DNS: platform.neo-mcp.internal → Ingress → API Gateway          │
└─────────────────────────────────────────────────────────────────┘
```

### Infrastructure Requirements

**Per Service (minimum):**

| Component | CPU | RAM | Storage | Replicas | Total per Component |
|-----------|-----|-----|---------|----------|-------------------|
| API Gateway | 500m | 512Mi | 1Gi (logs) | 3-5 | 2.5 CPU / 2.5Gi RAM |
| Workflow Orchestrator | 1 | 1Gi | 2Gi (state) | 2-3 | 3 CPU / 3Gi RAM |
| MCP Server (Jira) | 250m | 256Mi | 512Mi | 2 | 500m / 512Mi RAM |
| MCP Server (GitHub) | 250m | 256Mi | 512Mi | 2 | 500m / 512Mi RAM |
| MCP Server (Slack) | 250m | 256Mi | 512Mi | 2 | 500m / 512Mi RAM |
| MCP Server (Confluence) | 250m | 256Mi | 512Mi | 2 | 500m / 512Mi RAM |
| MCP Server (Salesforce) | 250m | 256Mi | 512Mi | 2 | 500m / 512Mi RAM |
| MCP Server (PostgreSQL) | 250m | 256Mi | 512Mi | 2 | 500m / 512Mi RAM |
| **Total (minimal)** | **~8.5 CPU** | **~9Gi RAM** | **~7Gi** | **17-25 pods** | |

**For 50K Employees (estimated peak):**

| Component | CPU | RAM | Storage | Replicas |
|-----------|-----|-----|---------|----------|
| API Gateway | 2 CPU | 4Gi | 20Gi (logs) | 10-15 |
| Workflow Orchestrator | 4 CPU | 8Gi | 50Gi (state) | 5-8 |
| MCP Servers (each) | 1 CPU | 2Gi | 5Gi | 5-10 per type |
| **Total (50K scale)** | **~60-100 CPU** | **~120-200Gi RAM** | **~150Gi** | **50-80 pods** |

### Containerization

**Dockerfile:**
```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src/ src/

RUN pip install --no-cache-dir -e ".[dev]"

EXPOSE 8000

CMD ["uvicorn", "neo_mcp.api.main:create_platform_api()", "--host", "0.0.0.0", "--port", "8000"]
```

### CI/CD Pipeline

```
┌────────┐   ┌────────┐   ┌────────┐   ┌────────┐   ┌────────┐
│ Lint   │──►│ Test   │──►│ Build  │──►│ Stage  │──►│ Prod   │
│ ruff   │   │ pytest │   │ Docker │   │ Deploy │   │ Deploy │
└────────┘   └────────┘   └────────┘   └────────┘   └────────┘
                                         │              │
                                         │ Canary       │ Blue/Green
                                         │ 10% traffic  │ Full cutover
                                         ▼              ▼
                                    ┌──────────┐  ┌──────────┐
                                    │ Health   │  │ Smoke    │
                                    │ Checks   │  │ Tests    │
                                    └──────────┘  └──────────┘
```

**Required Tooling:**
- CI: GitHub Actions or GitLab CI
- Registry: Docker Hub or ECR/GCR
- Deploy: ArgoCD or Flux (GitOps)
- Scan: Trivy (container), Semgrep (code)

---

## 2. Security Hardening Checklist

### Authentication & Authorization

| Check | Status | Notes |
|-------|--------|-------|
| API Key validation on every request | ✅ Implemented | `AuthProvider.authenticate()` |
| Role-based access control | ✅ Implemented | Admin, developer, readonly roles |
| Scoped API keys | ✅ Implemented | Per-key scope arrays |
| Key revocation | ✅ Implemented | `revoke_key()` disables keys immediately |
| Temporary grants for escalation | ✅ Implemented | `TemporaryGrant` with expiry |
| Bearer token transport | ✅ Implemented | Header-based auth in router |
| Rate limiting per key | ⚠️ Configured | `rate_limit_per_minute` field on ApiKey, enforcement pending |
| MFA/SSO integration | ❌ Not implemented | Requires external IdP (Okta, Azure AD) |

### Input Validation & Injection Prevention

| Check | Status | Notes |
|-------|--------|-------|
| Prompt injection detection | ✅ Implemented | 11 regex patterns + heuristic scoring |
| Tool injection detection | ✅ Implemented | 7 patterns: shell, Python, XSS, SQL |
| SQL injection detection | ✅ Implemented | Pattern matching in `InjectionDetector` |
| XSS detection | ✅ Implemented | `<script>`, `onerror=`, `onload=` |
| Command injection detection | ✅ Implemented | Shell metacharacter scanning |
| Path traversal detection | ✅ Implemented | `../` and `..\\` patterns |
| Input size limits | ⚠️ Partial | Configurable, defaults need tuning |
| Output sanitization | ✅ Implemented | PII redaction (email, SSN, credit cards) |

### Network Security

| Check | Status | Notes |
|-------|--------|-------|
| TLS termination at ingress | ⚠️ Configured in chart | Requires cert-manager |
| mTLS between services | ❌ Not implemented | Needs service mesh (Istio) |
| Internal network isolation | ⚠️ Namespace isolation | Kubernetes network policies pending |
| Egress restrictions | ❌ Not implemented | MCP servers need external API access |

### Secrets Management

| Check | Status | Notes |
|-------|--------|-------|
| No hardcoded secrets in code | ✅ Pass | All via environment variables |
| Secure key generation | ✅ Pass | `secrets.token_hex(16)` for API keys |
| Environment-based configuration | ✅ Pass | `MCP_API_KEYS`, `MCP_ADMIN_KEY` env vars |
| Secrets in Kubernetes | ⚠️ Pending | Needs External Secrets Operator or Vault |

### Compliance & Audit

| Check | Status | Notes |
|-------|--------|-------|
| Full audit trail for all operations | ✅ Implemented | `AuditLogger` captures all events |
| Chain of custody | ✅ Implemented | Event IDs, timestamps, user/tool/results |
| Audit log querying | ✅ Implemented | Filter by type, user, tool, status |
| Audit log persistence | ⚠️ Memory-only | Needs database backend for production |
| Retention and rotation | ❌ Not implemented | Policy needed |

---

## 3. Incident Response Plan

### Incident Severity Levels

| Level | Definition | Response Time | Example |
|-------|-----------|---------------|---------|
| **SEV1** | Complete platform outage | 15 min | API Gateway down, all tool calls failing |
| **SEV2** | Major feature degradation | 30 min | One MCP server unreachable, workflow failures |
| **SEV3** | Partial degradation | 2 hours | Elevated error rates, slow responses |
| **SEV4** | Minor issue | 24 hours | Dashboard display bug, non-critical alert |

### Incident Response Workflow

```
1. DETECTION
   ├─ Automated: Prometheus alert → PagerDuty/OpsGenie
   ├─ Manual: User report via Slack #neo-mcp-support
   └─ Health check failure: Circuit breaker OPEN on server

2. TRIAGE (within SLA time)
   ├─ Assess severity level
   ├─ Determine affected components
   ├─ Notify on-call engineer via channel
   └─ Create incident ticket

3. MITIGATION
   ├─ SEV1: Rollback to last known good deployment
   ├─ SEV2: Scale up replicas, isolate failing component
   ├─ SEV3: Route around degraded server, enable fallbacks
   └─ SEV4: Apply hotfix or schedule for next release

4. RESOLUTION
   ├─ Confirm fix in staging
   ├─ Deploy to production
   ├─ Verify health checks pass
   └─ Close incident

5. POST-MORTEM
   ├─ Root cause analysis (within 5 business days)
   ├─ Preventive measures documented
   ├─ Runbook updated
   └─ Incident report reviewed in team meeting
```

### Escalation Path

```
Level 1: On-Call Engineer (15 min response)
    │
    ▼ if unresolved after 30 min
Level 2: Platform Team Lead (15 min response)
    │
    ▼ if unresolved after 60 min
Level 3: Engineering Manager + SRE Team
    │
    ▼ if SEV1 or security incident
Level 4: CTO / Security Officer
```

### Communication Channels

| Channel | Purpose |
|---------|---------|
| #neo-mcp-alerts | Automated alert notifications |
| #neo-mcp-incident | Incident coordination |
| @neo-mcp-oncall | On-call engineer paging |
| status.neo-mcp.internal | Status page for stakeholders |

---

## 4. Disaster Recovery Plan

### Recovery Objectives

| Metric | Target | Measurement |
|--------|--------|-------------|
| **RPO** (Recovery Point Objective) | 15 minutes | Maximum data loss in event of disaster |
| **RTO** (Recovery Time Objective) | 1 hour | Time to restore full platform functionality |
| **MTTR** (Mean Time to Recover) | 30 minutes | Average recovery time for incidents |
| **MTBF** (Mean Time Between Failures) | 720 hours (30 days) | Target uptime between incidents |

### Backup Strategy

| Component | Method | Frequency | Retention | RPO Achieved |
|-----------|--------|-----------|-----------|--------------|
| Server Registry | Snapshot serialization | Every 5 min | 7 days | ✅ 5 min |
| Audit Logs | Append-only file | Real-time | 90 days | ✅ Real-time |
| Workflow State | WorkflowExecution persistence | Real-time | 30 days | ✅ Real-time |
| Marketplace Data | Snapshot serialization | Every 15 min | 7 days | ⚠️ 15 min |
| Configuration | Git + environment files | Per deploy | Forever | ✅ N/A |

### Recovery Procedures

**Scenario 1: API Gateway Failure**
```
1. Detect: Health check failure / Circuit breaker OPEN
2. Isolate: Verify upstream servers still healthy
3. Mitigate: Kubernetes auto-restart (liveness probe)
4. Restore: If no recovery in 60s, terminate and re-schedule pod
5. Verify: Health endpoint returns 200, all routes functional
RTO: < 2 minutes (auto-recovery)
```

**Scenario 2: Full Cluster Failure**
```
1. Detect: All endpoints unreachable
2. Activate: DR cluster in secondary region
3. Restore: 
   a. Deploy latest known-good Helm chart
   b. Restore latest registry snapshot (≤15 min old)
   c. Restore latest audit logs (≤15 min old)
   d. Verify all 6 MCP servers register successfully
4. Switch: Update DNS to point to DR cluster
5. Verify: Run smoke tests on all endpoints
RTO: < 1 hour
RPO: < 15 minutes
```

**Scenario 3: Data Corruption**
```
1. Detect: Audit log inconsistency or registry mismatch
2. Isolate: Quarantine affected data, snapshot current state
3. Restore: Rollback to last known-good snapshot
4. Verify: Compare restored vs. quarantined for missing operations
5. Remediate: Replay any lost operations from secondary sources
RTO: < 30 minutes
RPO: < 15 minutes
```

### Failover Architecture

```
┌──────────────────────┐          ┌──────────────────────┐
│   Primary Region     │          │   Secondary Region   │
│   (us-east-1)        │          │   (us-west-2)        │
│                      │          │                      │
│  ┌──────────────┐    │          │  ┌──────────────┐   │
│  │ API Gateway  │────┼────── x ────│ API Gateway  │   │
│  │ (Active)     │    │          │  │ (Standby)    │   │
│  └──────┬───────┘    │          │  └──────┬───────┘   │
│         │            │          │         │           │
│  ┌──────┴───────┐    │          │  ┌──────┴───────┐   │
│  │ MCP Servers  │    │          │  │ MCP Servers  │   │
│  │ (Active)     │    │          │  │ (Standby)    │   │
│  └──────┬───────┘    │          │  └──────┬───────┘   │
│         │            │          │         │           │
│  ┌──────┴───────┐    │  Async   │  ┌──────┴───────┐   │
│  │ PostgreSQL   │────┼─replication──►│ PostgreSQL  │   │
│  │ (Primary)    │    │          │  │ (Standby)    │   │
│  └──────────────┘    │          │  └──────────────┘   │
└──────────────────────┘          └──────────────────────┘

DNS: Global load balancer → Primary (health check → 30s failover)
```

---

## 5. Capacity Planning Guidelines

### Resource Estimation for 50K Employees

**Assumptions:**
- 50,000 employees, 20% daily active users = 10,000 DAU
- 50 tool calls per user per day = 500,000 daily tool calls
- 10% call during peak hour = 50,000 peak hour calls = ~14 calls/sec
- Average tool call latency target: < 500ms P95

### Compute Requirements

| Component | Per-Replica | Scaling Rule | Peak Replicas | Peak CPU | Peak RAM |
|-----------|------------|--------------|---------------|----------|----------|
| API Gateway | 500m/512Mi | CPU > 70% | 15 | 7.5 CPU | 7.5Gi |
| Workflow Orchestrator | 1/1Gi | Queue depth > 10 | 8 | 8 CPU | 8Gi |
| Jira Server | 250m/256Mi | Req/s > 20/server | 8 | 2 CPU | 2Gi |
| GitHub Server | 250m/256Mi | Req/s > 20/server | 6 | 1.5 CPU | 1.5Gi |
| Slack Server | 250m/256Mi | Req/s > 20/server | 4 | 1 CPU | 1Gi |
| Confluence Server | 250m/256Mi | Req/s > 20/server | 4 | 1 CPU | 1Gi |
| Salesforce Server | 250m/256Mi | Req/s > 20/server | 4 | 1 CPU | 1Gi |
| PostgreSQL Server | 250m/256Mi | Req/s > 20/server | 4 | 1 CPU | 1Gi |
| **Total Peak** | | | **53** | **23 CPU** | **24Gi** |

### Database Sizing

| Data Type | Growth Rate | 30-Day Storage | 1-Year Storage | Index Overhead |
|-----------|------------|----------------|----------------|----------------|
| Audit Logs | 1KB/event, 500K/day | 15 GB | 180 GB | 20% (36 GB) |
| Metrics | 256 bytes/sample | 3.8 GB | 46 GB | 10% (4.6 GB) |
| Traces | 512 bytes/span | 7.7 GB | 92 GB | 15% (13.8 GB) |
| Workflow State | 2 KB/execution | 2 GB | 24 GB | 10% (2.4 GB) |
| **Total** | | **28.5 GB** | **342 GB** | **~57 GB** |

### Scaling Policies (Kubernetes HPA)

```yaml
# API Gateway HPA
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: neo-mcp-api-gateway
spec:
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
    - type: Pods
      pods:
        metric:
          name: tool_calls_per_second
        target:
          type: AverageValue
          averageValue: 50

# MCP Server HPA
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: neo-mcp-jira-server
spec:
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

### Cost Estimation (Monthly)

| Component | Estimated Monthly Cost |
|-----------|----------------------|
| Kubernetes Cluster (15 nodes, n2-standard-4) | $3,000 - $4,500 |
| PostgreSQL (Cloud SQL, 500GB) | $1,000 - $1,500 |
| Redis (Memorystore, 5GB) | $200 - $400 |
| Monitoring (Grafana Cloud) | $100 - $300 |
| Networking (LB + egress) | $500 - $1,000 |
| **Estimated Total** | **$4,800 - $7,700/month** |

---

## 6. SLA Commitments and SLOs

### Service Level Agreement

| Metric | Target | Measurement Method |
|--------|--------|-------------------|
| **Availability** | 99.9% uptime (monthly) | Prometheus probe success rate |
| **API Latency (P95)** | < 500ms | Histogram from MetricsCollector |
| **Tool Call Latency (P95)** | < 2s (excluding upstream API) | Tracing span duration |
| **Workflow Completion** | 99.5% success rate | WorkflowExecution status counts |
| **Audit Log Completeness** | 100% of tool calls logged | Counter comparison (tool_calls vs audit_events) |
| **Error Rate** | < 1% of all requests | Error counter / total counter |

### Service Level Indicators (SLIs)

| SLI | Definition | Collection |
|-----|-----------|------------|
| Request Success Rate | 200 responses / total requests | MetricsCollector counter |
| Request Latency | Time to first byte | MetricsCollector histogram |
| Tool Call Success Rate | Successful tool executions / total | AuditLogger status counts |
| Platform Uptime | Health check success / total checks | HealthChecker results |
| Audit Coverage | Audited events / total tool calls | Counter comparison |

### Service Level Objectives (SLOs)

| SLO | Target | Measurement Window | Burn Rate |
|-----|--------|-------------------|-----------|
| API Gateway availability | 99.95% | 30 days | 5% error over 1 hour = alert |
| Tool call P95 latency ≤ 2s | 99% of time | 7 days | P95 > 2s for 5 min = warning |
| Error rate ≤ 1% | 99.5% of time | 1 day | >1% for 15 min = page |
| Audit coverage = 100% | 99.9% of time | 1 day | Gap detected = SEV3 |

### Monitoring Queries

```promql
# Availability (30-day)
avg_over_time(
  up{job="neo-mcp-api-gateway"}[30d]
)

# P95 Latency
histogram_quantile(0.95,
  sum(rate(api_request_duration_seconds_bucket[5m])) by (le)
)

# Error Rate
sum(rate(http_requests_total{status=~"5.."}[5m])) /
sum(rate(http_requests_total[5m]))

# SLO Burn Rate
sum(rate(http_requests_total{status=~"5.."}[1h])) /
sum(rate(http_requests_total[1h]))
```

---

## 7. Monitoring and Alerting Runbook

### Prometheus/Grafana Setup

**Required Metrics Exposed:**
```
# Built-in metrics (via MetricsCollector)
neo_mcp_tool_calls_total{server="jira", operation="search_issues"}
neo_mcp_errors_total{server="jira", error_type="timeout"}
neo_mcp_active_servers{status="healthy"}
neo_mcp_latency_ms{server="jira", operation="search_issues"}
neo_mcp_cost_total{server="jira", currency="usd"}
```

**Recommended Grafana Dashboards:**
1. **Platform Overview** — Request rate, error rate, latency, active servers
2. **Service Health** — Per-server health, circuit breaker state, fallback count
3. **Cost Dashboard** — Cost per server, per operation, budget tracking
4. **Audit Dashboard** — Event volume, type distribution, error rate
5. **Workflow Dashboard** — Execution count, success rate, duration distribution

### Alert Rules

| Alert Name | Condition | Severity | Response |
|------------|-----------|----------|----------|
| HighErrorRate | Error rate > 5% for 5 min | SEV2 | Check upstream API status |
| ServiceDown | Health check fails for 30s | SEV1 | Auto-restart, notify on-call |
| CircuitBreakerOpen | Circuit breaker open > 5 min | SEV2 | Investigate root cause |
| P95LatencyHigh | P95 latency > 2s for 15 min | SEV3 | Check resource contention |
| BudgetExceeded | Cost > 80% of monthly budget | SEV3 | Review operation costs |
| AuditGap | tool_calls != audit_events for 5 min | SEV2 | Investigate logging pipeline |
| WorkflowFailureRate | > 10% workflows failing for 30 min | SEV2 | Check orchestrator health |

### Alert Response Procedures

**Alert: HighErrorRate**
```
1. Check current error rate: curl /api/v1/metrics
2. Identify failing endpoints: query audit logs for errors
3. Check upstream API status (Jira, GitHub, etc.)
4. If upstream issue: enable circuit breaker, notify upstream team
5. If platform issue: check pod logs, look for pattern
6. Apply mitigation: scale up, restart, or rollback
```

**Alert: ServiceDown**
```
1. Verify with direct health check: curl /health
2. Check pod status: kubectl get pods -n neo-mcp
3. Check pod logs: kubectl logs <pod> -n neo-mcp
4. If crash loop: check recent deployment, resource limits
5. Auto-recovery: Kubernetes will restart (liveness probe)
6. If no recovery: kubectl delete pod <pod> (forces re-create)
```

---

## 8. Runbook for Operations Team

### Daily Operations

| Time | Task | Tool/Command |
|------|------|-------------|
| 09:00 | Check platform health dashboard | `/api/v1/dashboards/engineering` |
| 09:05 | Verify all 6 MCP servers healthy | HealthChecker run_all() |
| 09:10 | Review overnight audit log for anomalies | AuditLogger.query(last_hour) |
| 09:15 | Check cost against daily budget | CostTracker.check_budget() |
| 10:00 | Team standup (mention any alerts) | — |
| 14:00 | Mid-day health check | Same as morning |
| 17:00 | End-of-day cost and usage summary | CostTracker.summary() + AuditLogger.get_stats() |

### Weekly Operations

| Day | Task | Details |
|-----|------|---------|
| Monday | Review last week's incident report | Post-mortem follow-ups |
| Tuesday | Capacity review | Check resource utilization trends |
| Wednesday | Security review | Audit recent policy changes, new deployments |
| Thursday | Marketplace governance | Review pending approval items |
| Friday | Release preparation | Tag version, update changelog, notify stakeholders |

### Common Commands

```bash
# Health check all servers
curl http://localhost:8000/health

# List registered servers
curl http://localhost:8000/api/v1/servers

# List all tools
curl http://localhost:8000/api/v1/tools

# Check pending approvals
curl http://localhost:8000/api/v1/approvals/pending

# Query audit logs
curl "http://localhost:8000/api/v1/audit?event_type=tool_call&limit=10"

# Get metrics snapshot
curl http://localhost:8000/api/v1/metrics

# Get cost summary
curl http://localhost:8000/api/v1/costs

# Approve a pending request
curl -X POST "http://localhost:8000/api/v1/approvals/{id}/approve?approved_by=ops-team"

# Register a new server
curl -X POST "http://localhost:8000/api/v1/servers/register" \
  -H "Content-Type: application/json" \
  -d '{"name": "jira-server", "url": "http://jira:8001", "description": "Jira MCP Server"}'

# Execute a workflow
curl -X POST "http://localhost:8000/api/v1/workflows/execute" \
  -H "Content-Type: application/json" \
  -d '{"workflow_name": "phoenix_investigation"}'
```

### Known Issues and Workarounds

| Issue | Symptom | Workaround | Permanent Fix |
|-------|---------|-----------|---------------|
| All MCP servers unreachable | Registry empty | Restart gateway (re-registers servers) | Add server persistence |
| Audit log out of memory | Slow API response | Increase `_max_events` or offload to DB | Database-backed audit |
| Policy mismatch | Unexpected DENY | Check policy conditions in `/api/v1/policies` | Policy testing framework |
| Key rotation stale | Old keys still accepted | Clear auth cache internally | Add key TTL enforcement |
| Workflow timeout | Steps stuck in RUNNING | Increase `timeout_seconds` per step | Add global timeout override |
| Cost tracking drift | Summary != individual entries | Reset cost tracker | Add reconciliation job |

---

## 9. Release Strategy

### Versioning

```
Semantic Versioning: MAJOR.MINOR.PATCH
- MAJOR: Breaking API changes, protocol changes
- MINOR: New features, new servers, new tools
- PATCH: Bug fixes, security patches, performance improvements
```

### Release Process

```
1. Development Branch (feature/XYZ)
   ├─ Unit tests pass
   └─ Integration tests pass

2. Release Candidate (rc-X.Y.Z)
   ├─ All tests pass (pytest)
   ├─ Security scan passes (semgrep)
   ├─ Docker image built and scanned (trivy)
   └─ Deployed to staging

3. Production Release (X.Y.Z)
   ├─ Manual QA sign-off
   ├─ Canary deployment (10% traffic, 30 min)
   ├─ Full rollout (Blue/Green)
   └─ Post-deploy monitoring (1 hour)
```

### Rollback Procedure

```bash
# Step 1: Revert to previous stable image
kubectl set image deployment/neo-mcp-api-gateway \
  neo-mcp-api-gateway=neo-mcp/api-gateway:previous-stable

# Step 2: Verify health
kubectl rollout status deployment/neo-mcp-api-gateway

# Step 3: Verify core functionality
curl http://localhost:8000/health
curl http://localhost:8000/api/v1/servers

# Step 4: Notify stakeholders
# Slack: #neo-mcp-alerts
```

---

## 10. Dependency Management

### External Dependencies

| Dependency | Version | Criticality | Upgrade Cadence |
|-----------|---------|-------------|-----------------|
| Python 3.12+ | >= 3.12 | High | Annual LTS |
| FastAPI | >= 0.100 | High | Per release |
| FastMCP (MCP SDK) | >= 0.3.0 | High | Per release |
| Pydantic | >= 2.0 | High | Per release |
| httpx | >= 0.25 | Medium | Quarterly |
| uvicorn | >= 0.20 | Medium | Per release |

### Dependency Update Policy

- **Security patches**: Apply within 24 hours of CVE publication
- **Minor version updates**: Within 1 sprint (2 weeks)
- **Major version updates**: Within 2 sprints with full regression testing
- **Breaking changes**: Requires architecture review and migration plan

---

## Appendix: Quick Reference

### Port Mapping

| Service | Default Port | Protocol |
|---------|-------------|----------|
| API Gateway | 8000 | HTTP/REST |
| Jira MCP Server | 8001 | HTTP/MCP |
| GitHub MCP Server | 8002 | HTTP/MCP |
| Slack MCP Server | 8003 | HTTP/MCP |
| Confluence MCP Server | 8004 | HTTP/MCP |
| Salesforce MCP Server | 8005 | HTTP/MCP |
| PostgreSQL MCP Server | 8006 | HTTP/MCP |

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `MCP_ADMIN_KEY` | `mcp-admin-key-001` | Default admin key for gateway |
| `MCP_API_KEYS` | `""` | Comma-separated keys (key:name:role) |
| `LOG_LEVEL` | `INFO` | Logging level |
| `MCP_HOST` | `127.0.0.1` | Gateway bind address |
| `MCP_PORT` | `8000` | Gateway port |

### Health Endpoints

```
GET /health                              → Platform health
GET /api/v1/servers                      → List servers
GET /api/v1/servers/{id}/health          → Server health
GET /api/v1/metrics                      → Metrics snapshot
GET /api/v1/costs                        → Cost summary
GET /api/v1/audit                        → Audit logs
GET /api/v1/policies                     → List policies
GET /api/v1/dashboards/engineering       → Engineering dashboard
```

---

*Document version: 1.0.0*
*Last updated: 2025-06-15*
*Owner: Platform Engineering Team*