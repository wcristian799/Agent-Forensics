# Demo

From the repository root:

```bash
python3 -m pip install -e .
af record \
  --name poisoned-context-demo \
  --cwd examples \
  --diagnosis-config diagnosis.json \
  -- python3 demo_agent.py

# Use the trace path printed above:
af diagnose .af/traces/<trace-id> --trials 3
```

Expected top cause: `ctx-stale-api-cache`.
