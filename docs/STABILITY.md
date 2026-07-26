# Stability policy

Version 1.0 establishes the following compatibility boundary for the 1.x line:

- public names exported from `agent_forensics`;
- documented CLI command names and primary arguments;
- REST paths under `/api/v1`;
- trace schema `2.0` and preservation of unknown extension fields;
- `.aftrace` validation and integrity semantics.

Minor versions may add optional fields, commands, integrations and adapters. A breaking change to stable public behavior requires a major version.

## Stable does not mean infallible

The release is tested and has a documented interface. It remains an open-source engineering toolkit; stochastic agents, external services, untrusted code and deployment-specific infrastructure can introduce failure modes outside the library's control.
