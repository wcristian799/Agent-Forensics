# Changelog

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

### Verification

- 59 automated tests;
- 77% statement coverage;
- AgentFailBench 12/12 counterfactual top-1 versus 6/12 heuristic;
- clean wheel installation and release smoke tests.
