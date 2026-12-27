---
name: hub-devops
description: Grafana, Prometheus, Loki, Tempo, Mimir, Alloy, OpenTelemetry, alerting, cardinality, dashboards, profiling, and incident investigations. Use for observability or production monitoring. Not for Feishu docs (hub-content-docs) or code features (hub-software-core).
version: 1.0.0
---

# Observability, Grafana, and incident response

## Use when
The task is monitoring, observability, dashboards, alerts, or incident diagnosis.

## Do not use for
Application feature code, document conversion, or strategy.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 16

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>grafana-alerting-irm</code> | <code>SKILL/devops/tier2/grafana-alerting-irm/SKILL.md</code> | Configure Grafana Alerting, Incident Response Management (IRM), and SLOs end-to-end — provisions Gra |
| <code>grafana-alloy</code> | <code>SKILL/devops/tier2/grafana-alloy/SKILL.md</code> | Build a unified telemetry pipeline with Grafana Alloy — one OpenTelemetry-compatible binary that col |
| <code>grafana-beyla</code> | <code>SKILL/devops/tier2/grafana-beyla/SKILL.md</code> | Auto-instrument an application's HTTP / gRPC / DB traffic with Grafana Beyla eBPF — no code changes, |
| <code>grafana-dashboarding</code> | <code>SKILL/devops/tier2/grafana-dashboarding/SKILL.md</code> | Build, modify, and ship Grafana dashboards as JSON via the HTTP API — panel types (timeseries / stat |
| <code>grafana-loki-label-analyzer</code> | <code>SKILL/devops/tier1/grafana-loki-label-analyzer/SKILL.md</code> | Grafana Loki label schemas only. |
| <code>grafana-mimir</code> | <code>SKILL/devops/tier2/grafana-mimir/SKILL.md</code> | Stand up Grafana Mimir for horizontally scalable, multi-tenant, long-term Prometheus + OTLP metrics |
| <code>grafana-opentelemetry</code> | <code>SKILL/devops/tier2/grafana-opentelemetry/SKILL.md</code> | Instrument any app with OpenTelemetry and ship metrics / logs / traces to Grafana Cloud or self-host |
| <code>grafana-oss</code> | <code>SKILL/devops/tier1/grafana-oss/SKILL.md</code> | Configure Grafana OSS — provisions dashboards from YAML, sets up data sources (Prometheus / Loki / T |
| <code>grafana-profilecli-insights</code> | <code>SKILL/devops/tier2/grafana-profilecli-insights/SKILL.md</code> | Query live Pyroscope profiles with profilecli, analyze them with pprof, and correlate hot functions |
| <code>grafana-prometheus</code> | <code>SKILL/devops/tier2/grafana-prometheus/SKILL.md</code> | Prometheus and Grafana Cloud Metrics overview including PromQL query language, Metrics Drilldown, al |
| <code>grafana-prometheus-cardinality-troubleshooter</code> | <code>SKILL/devops/tier2/grafana-prometheus-cardinality-troubleshooter/SKILL.md</code> | Diagnostic guide for active Prometheus cardinality problems — slow queries, OOMing Prometheus, high |
| <code>grafana-prometheus-label-strategy</code> | <code>SKILL/devops/tier2/grafana-prometheus-label-strategy/SKILL.md</code> | Prometheus label schemas on Grafana Cloud only. |
| <code>grafana-promql</code> | <code>SKILL/devops/tier3/grafana-promql/SKILL.md</code> | Write, validate, and optimize PromQL for Prometheus / Grafana Mimir / Grafana Cloud Metrics. |
| <code>grafana-pyroscope</code> | <code>SKILL/devops/tier3/grafana-pyroscope/SKILL.md</code> | Continuously profile applications with Grafana Pyroscope and read the result as flame graphs. |
| <code>grafana-skill-authoring</code> | <code>SKILL/devops/tier2/grafana-skill-authoring/SKILL.md</code> | Author, audit, and improve Grafana SKILL.md files against Anthropic's published Agent Skills guidanc |
| <code>grafana-tempo</code> | <code>SKILL/devops/tier2/grafana-tempo/SKILL.md</code> | Stand up Grafana Tempo as a cost-efficient distributed-tracing backend that only needs object storag |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
