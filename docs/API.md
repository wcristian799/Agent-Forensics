# REST API v1

Start the server:

```bash
AF_SERVER_TOKEN='long-random-value' \
  af server --store .af/traces --listen 0.0.0.0:8765
```

The server is read-only unless `--allow-execution` is supplied. Non-loopback binds require a token.

## Authentication

```http
Authorization: Bearer <token>
```

## Discovery

- `GET /api/v1/health`
- `GET /api/v1/metrics`
- `GET /api/v1/integrations`
- `GET /api/v1/openapi.json`

## Trace reads

- `GET /api/v1/traces`
- `GET /api/v1/traces/{trace_id}`
- `GET /api/v1/traces/{trace_id}/events`
- `GET /api/v1/traces/{trace_id}/validate`
- `GET /api/v1/traces/{trace_id}/integrity`
- `GET /api/v1/traces/{trace_id}/artifacts/{filename}`

## Execution endpoints

Enabled only with `--allow-execution`:

```http
POST /api/v1/traces/{trace_id}/replay
Content-Type: application/json

{
  "timeout": 600,
  "sandbox": "docker",
  "docker_image": "python:3.13-slim",
  "docker_network": "none"
}
```

```http
POST /api/v1/traces/{trace_id}/diagnose
Content-Type: application/json

{
  "trials": 3,
  "workers": 4,
  "max_candidates": 50,
  "use_cache": true,
  "sandbox": "local"
}
```

Replay and diagnosis requests are appended to `server-audit.jsonl` using a tamper-evident hash chain.
