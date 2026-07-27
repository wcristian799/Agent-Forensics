# Security policy

## Supported version

The `1.x` line receives security fixes.

## Reporting a vulnerability

Do not open a public issue containing exploit details, credentials or private traces. Contact the maintainers privately through the repository security advisory flow.

## Responsável pelo projeto

O mantenedor principal e responsável pela coordenação de segurança é **Wellington Cristian de Almeida Santos** (`@wcristian799`).

- GitHub: [@wcristian799](https://github.com/wcristian799)
- LinkedIn: [Wellington Cristian](https://www.linkedin.com/in/wellington-cristian-b3b7b3b2/)

Use o fluxo privado de Security Advisories do GitHub para vulnerabilidades. Não envie segredos ou traces privados pelo LinkedIn ou por issues públicas.

## Security boundary

Agent Forensics executes recorded commands. A trace may contain source code, prompts, credentials, personal data and proprietary tool output. Use disposable containers or VMs for untrusted agents.

Implemented controls:

- trace redaction for credentials, cookies, JWTs, private keys and sensitive query parameters;
- strict trace schema and SHA-256 artifact integrity;
- safe archive extraction and expansion limits;
- optional AES-GCM encrypted archives;
- HMAC signatures;
- hash-chained execution audit log;
- read-only server by default;
- Bearer auth for remote binds;
- explicit opt-in for API execution;
- hardened Docker replay with network disabled by default;
- retention dry-run and purge.

Limitations:

- pattern redaction is not complete DLP;
- exact network cassettes may contain sensitive response bytes;
- HMAC signing requires secure external secret management;
- application-layer encryption does not replace encrypted disks, S3 SSE/KMS or database encryption;
- bearer authentication is not multi-user RBAC;
- compliance depends on deployment policy and organizational controls.

See [`docs/SECURITY_COMPLIANCE.md`](docs/SECURITY_COMPLIANCE.md) and [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md).
