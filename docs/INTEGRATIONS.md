# Integrations

Agent Forensics keeps the core dependency-free. Framework adapters are duck-typed, notification integrations use the Python standard library, and remote storage clients are optional extras.

## Readiness matrix

```bash
af integrations status
af integrations status --json
```

The status command is offline: it checks local packages, executables and whether the usual environment variables are present, without contacting providers. Framework adapters remain available even when the target framework is not installed; the `configured` field indicates whether that runtime package is present.

## Agent frameworks

- `LangGraphAdapter`: run/chain/LLM/message/tool lifecycle.
- `AG2Adapter`: AutoGen/AG2 agent messages and tools.
- `CrewAIAdapter`: task start/end and outputs.
- `OpenAIAgentsAdapter`: agent start/end and tools.
- `MCPClientAdapter`: tool discovery and calls.
- `BaseAdapter`: custom framework-neutral integration.

Adapters write the same stable event types consumed by the intervention engine: `context.item`, `agent.message`, `tool.call`, spans and decisions.

## GitHub

```bash
GITHUB_TOKEN=... af integrations github TRACE --repo owner/repo --issue 123
```

Without `--issue`, Agent Forensics creates a new issue. With `--issue`, it posts an issue/PR comment.

## GitLab

```bash
GITLAB_TOKEN=... af integrations gitlab TRACE --project group/project --issue 123
```

The project path is URL-encoded and the diagnosis is posted as an issue note.

## Slack

```bash
SLACK_WEBHOOK_URL=... af integrations slack TRACE
```

Uses an incoming webhook with a plain-text fallback and Block Kit layout.

## Generic webhook

```bash
af integrations webhook TRACE --url https://example.test/hook \
  --header 'X-Internal-Token=value'
```

The payload contains the trace manifest and diagnosis report.

## CI summaries

```bash
af integrations ci-summary TRACE
```

When `GITHUB_STEP_SUMMARY` exists, the summary is appended at that path; otherwise `agent-forensics-summary.md` is created.

## OpenTelemetry

```bash
af export TRACE --format otel --output otel.json \
  --endpoint http://localhost:4318/v1/traces
```

## S3 and MinIO

```bash
pip install '.[s3]'
AF_S3_ENDPOINT_URL=http://localhost:9000 \
  af upload TRACE --backend s3 --bucket traces --region us-east-1
```

`--endpoint-url` makes the backend work with S3-compatible services such as MinIO. IAM, TLS, bucket encryption and retention are deployment responsibilities.

## PostgreSQL

```bash
pip install '.[postgres]'
AF_DATABASE_URL=postgresql://... af upload TRACE --backend postgres
```
