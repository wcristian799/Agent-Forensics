# Threat Model

## Assets

- source code and repository history;
- prompts, messages, memory and retrieved documents;
- API credentials and session tokens;
- tool outputs and HTTP payloads;
- exact network cassette responses;
- personal or regulated data;
- proprietary benchmark tasks;
- checkpoint archives and remote storage credentials.

## Trust boundaries

1. User invoking the CLI.
2. Recorded agent process.
3. Replay/diagnosis subprocess.
4. Local filesystem and checkpoint extraction.
5. Proxy and upstream HTTP service.
6. PostgreSQL/S3 backends.
7. Consumer of exported bundles.

## Credential leakage

Pattern-based redaction can miss unknown formats.

Mitigations:

- short-lived restricted credentials;
- organization-specific redaction before recording;
- inspect traces before sharing;
- optional AES-GCM encrypted `.aftrace` files and private encrypted storage;
- no public upload by default.

## Arbitrary command execution

`record`, `replay`, `diagnose` and `minimize` execute user or trace-supplied commands.

Mitigations:

- never replay untrusted traces directly on a workstation;
- use `--sandbox docker`, rootless containers or disposable VMs;
- restrict network and mounts;
- treat trace manifests as executable specifications.

## Archive and OCI attacks

Crafted archives can attempt traversal, links, device extraction or resource exhaustion. `safe_extract` rejects traversal, symbolic/hard links, device files, excessive members and excessive declared expansion. OCI manifest and layer digests are checked during restore. `.aftrace` imports additionally require strict schema and integrity validation.

## Sensitive workspace capture

Default excludes are not a complete allowlist.

Mitigations:

- record from a minimal worktree;
- inspect archive inventories;
- avoid secrets inside source directories;
- configure external sandbox mounts.

## Network cassette disclosure

Request headers stored in traces are redacted. Cassette response bodies are byte-exact to preserve deterministic replay and may contain sensitive information.

Mitigations:

- private file permissions;
- short retention;
- encrypt cassette storage;
- use synthetic/test accounts;
- sanitize before publication.

## Replay mismatch and false attribution

An intervention can correlate with success without being unique or sufficient across environments.

Mitigations:

- repeated trials;
- report all positive-lift interventions;
- network/workspace checkpoints;
- distinguish engineering confidence from formal posterior probability;
- validate across seeds and environments.

## Remote storage compromise

S3/PostgreSQL can expose complete portable bundles.

Mitigations:

- least-privilege roles;
- server-side encryption and TLS;
- private buckets and database networks;
- lifecycle/retention rules;
- separate production and benchmark stores.

## Web/API exposure

The explorer and API can serve artifacts containing sensitive data or execute trace commands when explicitly enabled.

Mitigations:

- localhost default;
- non-loopback server binds require a bearer token;
- execution endpoints are disabled by default;
- execution requests are appended to a hash-chained audit JSONL file;
- no CORS and no CDN/third-party scripts;
- use TLS and authenticated ingress when shared.

## Denial of service

Large workspaces and many interventions consume CPU, disk and process slots.

Mitigations:

- timeouts, Docker resource limits and bounded workers;
- candidate limits;
- snapshot hash size limits;
- archive member and expansion limits;
- content-addressed cache pruning and external quotas for hosted use.
