# Performance

## Parallel counterfactual evaluation

`af diagnose --workers N` evaluates candidate interventions concurrently. Each candidate can run multiple trials. Use the smallest concurrency that the test environment can sustain reliably.

## Diagnosis cache

`diagnosis.json` stores a cache key derived from intervenable events, evaluator configuration, trial count, timeout and candidate limit. A matching request reuses the report. `--no-cache` forces new trials.

## Content-addressed incremental snapshots

`af record` creates a normal portable `workspace-before.tar.gz` and a `workspace-before.cas.json` index. File bytes are stored by SHA-256 in `.af/cache/workspaces/objects`, allowing unchanged files to be reused across traces.

```bash
af cache stats --root .af/cache/workspaces
af cache prune --root .af/cache/workspaces --max-bytes 1073741824
```

The shared cache is an optimization, not part of the portable trace contract. `.aftrace` archives remain self-contained.
