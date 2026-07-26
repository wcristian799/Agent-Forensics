# Security and compliance controls

Agent Forensics provides engineering controls that can support an organization's security program. It does not certify compliance by itself.

## Controls

- sensitive key/header/cookie/JWT/PEM/query redaction in recorded traces;
- strict schema and per-artifact SHA-256 verification;
- safe archive extraction with traversal, links, devices and expansion checks;
- optional AES-GCM encrypted archives using PBKDF2-derived keys;
- HMAC-SHA256 detached signatures;
- hash-chained server audit log;
- read-only REST server by default;
- bearer token required for non-loopback binds;
- remote execution disabled unless explicitly enabled;
- retention dry-run and purge command;
- hardened Docker replay with no network by default.

## Operational responsibilities

Use a secrets manager/KMS for passphrases and signing keys, external identity and reverse proxy controls for shared deployments, encrypted disks/object stores, appropriate logging/SIEM, legal retention rules, and disposable execution environments for untrusted code.
