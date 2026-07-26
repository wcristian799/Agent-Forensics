# Architecture

```mermaid
flowchart LR
    Agent[Agent / CLI / IDE] --> Recorder[Recorder + SDK]
    Agent --> Proxy[HTTP Proxy]
    Recorder --> Trace[Trace Bundle]
    Proxy --> Trace
    Trace --> Archive[Portable Archive]
    Trace --> CAS[Incremental CAS]
    Trace --> Replay[Local / Docker Replay]
    Replay --> Engine[Counterfactual Engine]
    Engine --> Min[ddmin]
    Engine --> Report[Diagnosis Report]
    Report --> UI[CLI / REST / Web UI]
    Report --> Integrations[GitHub / GitLab / Slack / OTLP]
    Trace --> Backends[Local / S3-MinIO / PostgreSQL]
```

## Components

- **Recorder** captures process result, environment allowlist, filesystem snapshots and Git diff.
- **SDK/adapters** emit framework-neutral messages, contexts, tools, spans and decisions.
- **Proxy/cassette** freezes HTTP responses for deterministic replay.
- **TraceBundle** is the stable local evidence model.
- **Replay** restores archive/Git/OCI/CAS checkpoints and executes locally or in Docker.
- **Diagnosis** evaluates removals/replacements over repeated trials in parallel.
- **Minimizer** applies delta debugging to find a minimal failing input set.
- **Security** handles integrity, encryption, signatures, audit chain and retention.
- **Server/UI** exposes read APIs by default and optional audited execution endpoints.
- **Integrations/backends** publish results and archive traces.
