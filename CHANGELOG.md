# Changelog

## 1.1.0

Open-source completeness and integration-readiness release.

### New

- self-contained `af demo` command that executes a real subprocess lifecycle: record, exact replay, counterfactual diagnosis and `ddmin`;
- `af integrations status` readiness matrix for framework adapters, notifications, telemetry, storage, security and sandbox tools;
- `/api/v1/integrations` REST endpoint and expanded OpenAPI 3.1 document;
- HTTP proxy support for HEAD and OPTIONS plus a 32 MiB request limit;
- accurate visual README overview and fully revised Portuguese documentation;
- pytest source-layout configuration and expanded public API exports.

### Verification

- 63 automated tests;
- 77% statement coverage;
- AgentFailBench 12/12 counterfactual top-1 versus 6/12 log heuristic;
- built-in real-subprocess demo: exact replay, `0% → 100%` success lift and 75% ddmin reduction;
- clean wheel install, security lifecycle and portable trace smoke tests.

## 1.0.0

Stable open-source release.

### Causal debugging

- context, message and tool-result remove/replace interventions;
- repeated parallel trials, cache and confidence scoring;
- `ddmin` minimal failing traces;
- mixed-input AgentFailBench.

### Replay and performance

- archive, Git and OCI checkpoints;
- local and hardened Docker replay;
- deterministic HTTP cassettes;
- content-addressed incremental workspace snapshots;
- cache stats and pruning.

### SDK and integrations

- Python SDK with spans, decisions and sync/async decorators;
- LangGraph, AG2/AutoGen, CrewAI, OpenAI Agents and MCP adapters;
- GitHub issues/comments, GitLab notes, Slack incoming webhooks, generic webhooks and CI summaries;
- OpenTelemetry export;
- local, S3/MinIO and PostgreSQL backends.

### API, UI and security

- trace explorer and multi-trace dashboard;
- REST API v1, metrics and OpenAPI 3.1;
- read-only default, bearer auth and execution audit;
- SHA-256 artifact integrity and verified `.aftrace` exchange;
- optional AES-GCM encryption, HMAC signatures and hash-chained audit logs;
- retention purge.
