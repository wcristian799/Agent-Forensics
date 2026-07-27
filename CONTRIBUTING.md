# Contributing

## Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e ".[dev]"
python3 -m unittest discover -s tests -v
```

The core runtime deliberately uses the standard library. Framework adapters must remain importable without installing their target framework. S3, PostgreSQL and cryptography integrations stay behind optional extras.

## Pull requests

A change should include:

- a focused description of the failure or capability;
- automated tests;
- documentation for user-visible behavior;
- benchmark impact when diagnosis behavior changes;
- no credentials, proprietary traces or exact production network cassettes.

## Adding an intervention type

Update:

1. `interventions.EVENT_SPECS` with stable ID and mutable value keys;
2. SDK or adapter emission;
3. serialization consumed by diagnosis runners;
4. unit tests for remove and replacement;
5. trace-schema documentation.

## Adding a framework adapter

Adapters must:

- use duck typing and avoid mandatory framework imports;
- emit stable IDs across retries when the framework exposes them;
- map messages, tool results and context separately;
- avoid serializing opaque framework-private objects without conversion;
- include tests using simple fake objects or direct callback calls.

## Adding a synthetic benchmark case

Add an entry to `benchmarks/cases.json` with:

- unique `id` and `category`;
- expected claims;
- stable hidden `causal_id`;
- correct input, distractor and causal input;
- replacement when meaningful.

Run:

```bash
af benchmark --cases benchmarks/cases.json --output benchmark-results --trials 1
```

## Adding a real-world corpus case

A localization case must include:

- issue/repository/base-commit provenance;
- a portable Agent Forensics trace;
- reproducible success criteria;
- independently verified cause label or accepted set of causes;
- no secrets or license-incompatible artifacts.

Metadata-only SWE-bench imports are valid provenance records but are not counted as localization observations.

## Code style

- Python 3.11+ type hints.
- Standard-library solutions preferred.
- Dataclasses for stable data contracts.
- Explicit error handling around subprocesses, archives, files and untrusted JSON.
- No hidden network calls in tests.
## Autoria e governança

O Agent Forensics foi criado por **Wellington Cristian de Almeida Santos** (`@wcristian799`), mantenedor principal do projeto.

- GitHub: [@wcristian799](https://github.com/wcristian799)
- LinkedIn: [Wellington Cristian](https://www.linkedin.com/in/wellington-cristian-b3b7b3b2/)
- Governança: [`docs/GOVERNANCE.md`](docs/GOVERNANCE.md)
- Autores: [`AUTHORS.md`](AUTHORS.md)

Contribuições devem preservar os arquivos de licença, autoria, citação e atribuição. A autoria de cada contribuição permanece registrada no histórico Git.

