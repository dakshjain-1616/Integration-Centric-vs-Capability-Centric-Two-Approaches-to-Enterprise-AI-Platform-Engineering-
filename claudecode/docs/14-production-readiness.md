# 14 — Production Readiness Assessment

> An honest assessment of what is ready, what is required before each phase, and the residual
> risks a Principal Engineer would put in front of leadership.

## 1. Readiness scorecard

| Dimension | Target bar | Status (this design) | Gap to close before GA |
|---|---|---|---|
| **Architecture** | Plane separation, enforced gateway boundary | ✅ designed | Load-test gateway at peak RPS |
| **Security** | Injection-resistant, least-privilege, DLP, audit | ✅ designed | External red-team + pen-test sign-off |
| **Governance** | Policy-as-code, approvals, guardrails | ✅ designed | Legal/compliance review of policy set |
| **Permissions** | RBAC+ABAC, OBO, JIT grants | ✅ designed | IdP integration hardening, access-review automation |
| **Reliability** | Durable workflows, degradation, SLOs | ✅ designed | Chaos + game-day evidence at scale |
| **Observability** | Traces/metrics/cost/security + dashboards | ✅ designed | Wire SIEM detections; tune alerts |
| **Discovery/Registry** | Semantic + policy-filtered discovery | ✅ designed | Index quality eval at thousands of tools |
| **Context engineering** | Budgeting, compression, memory governance | ✅ designed | Tune ranking weights on real workloads |
| **Marketplace** | Certify/version/govern | ✅ designed | Certification pipeline throughput |
| **Multi-agent** | Coordinator + specialists + A2A bus | ✅ designed | Quality evals on coordination |
| **Deployment/Scale** | Multi-region, multi-cloud, 50k | ✅ designed | Progressive capacity ramp |
| **Compliance** | SOC2 / GDPR / HIPAA-style | ✅ mapped | Formal audits & certifications |

Legend: this is a design proposal; "✅ designed" means the architecture and reference shapes
exist and are internally consistent — not that code is in production.

## 2. Go-live gates (each must be green per phase)

**Security & compliance**
- [ ] Threat model reviewed; STRIDE/AI risks mitigated ([08-security](08-security.md))
- [ ] External red-team incl. prompt-injection suite; criticals closed
- [ ] DLP + egress controls verified; `Restricted` exfiltration provably blocked
- [ ] Audit log immutability + completeness validated; SIEM detections live
- [ ] SOC2 controls mapped & evidenced; GDPR residency + erasure tested; HIPAA path (BAA, PHI
      handling) validated where in scope

**Reliability**
- [ ] SLOs defined with error budgets; alerting + on-call runbooks
- [ ] Chaos tests pass (server kill, latency, region loss); workflows always resumable
- [ ] Idempotency + saga compensation verified for write workflows
- [ ] DR drill meets RPO/RTO

**Governance & permissions**
- [ ] Global guardrails enforced and tested (the three canonical examples + more)
- [ ] Approval workflows e2e (route, dual-control, timeout, resume)
- [ ] Least-privilege defaults; JIT grants expire; access reviews automated

**Operability**
- [ ] Dashboards per audience; cost attribution + budgets live
- [ ] Kill-switch (agent/server/tool/global) tested
- [ ] Runbooks for: rogue agent, poisoned tool, region failover, cost runaway, mass-deny incident

**Quality**
- [ ] Eval harness with golden tasks; regression gates on profile/model changes
- [ ] Grounding/citation enforced; uncited claims flagged
- [ ] Pilot UAT sign-off from a real business unit

## 3. Key risks & mitigations (the leadership view)

| Risk | Severity | Mitigation | Residual |
|---|---|---|---|
| **Prompt injection causes harmful action** | High | Privilege bounding makes harm unreachable even if model is fooled; approvals on writes; DLP | Low — bounded by policy, not model |
| **Over-broad agent access (scope creep)** | High | Least-privilege defaults, certification scope review, periodic access reviews | Medium — needs ongoing governance discipline |
| **Context explosion → cost/latency blowups** | Medium | Budgets, compression, sub-agent isolation, cost anomaly alerts | Low–Medium |
| **Tool supply-chain (rug pull)** | Medium | Signed manifests, version pinning, re-certification | Low |
| **Agent makes confident-but-wrong claims** | Medium | Grounding/citations, critic agent, human approval for high-stakes outputs | Medium — inherent to LLMs; manage with HITL |
| **Adoption fails (low trust/value)** | Medium | Phased rollout, transparency (citations + audit), exec ROI dashboards | Medium |
| **Central platform becomes bottleneck** | Medium | Self-service marketplace; BU-owned servers behind common rails | Low |
| **Regulatory non-compliance** | High | Residency routing, classification, audit, formal certifications before scale | Low after audits |

## 4. What I would tell the CTO

- **This is deployable in phases, not as a big bang.** Start read-only with full audit on five
  high-value systems; prove value and safety; then unlock governed writes and self-service.
- **The security story does not depend on the model behaving.** The enforced gateway boundary,
  least-privilege OBO, and global guardrails mean a hijacked agent is contained by *policy*. That
  is the single most important property and it's architectural, not aspirational.
- **The two hardest ongoing disciplines are governance hygiene (scope creep, access reviews) and
  AI quality (grounding, evals).** Both are addressed in the design but require staffing and
  process, not just code.
- **Cost is controllable but must be watched** — model right-sizing, prompt caching, and context
  budgeting are the levers, all instrumented from day one.
- **Compliance is mapped, not yet certified.** Formal SOC2/GDPR/HIPAA validation is a Phase-3 gate
  with the controls already designed in.

## 5. Success metrics (post-launch)

- **Value:** active users/week, workflows/day, median time-saved per workflow, task success rate,
  top adopted workflows, business-unit NPS.
- **Safety:** zero unbounded-privilege incidents, % actions correctly gated, injection-attempt
  block rate, mean-time-to-detect security anomalies.
- **Reliability:** SLO attainment, workflow resumption success, partial-degradation rate.
- **Economics:** cost per successful outcome (trending down via caching/right-sizing), chargeback
  accuracy.

## 6. Bottom line

The architecture is **coherent, defense-in-depth, and scale-aware**, and it treats the genuinely
novel risks of agentic AI — context explosion, prompt injection, unbounded privilege, auditability
— as first-class design concerns rather than afterthoughts. With the phased rollout and the go-live
gates above, it is a credible foundation for deploying MCP-powered AI across a Fortune-500
organization.
