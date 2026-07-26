# Real-world AgentFailBench bridge

Agent Forensics can import the official SWE-bench JSON/JSONL schema without
vendoring its repositories, Docker images or gold patches into this package.

```bash
af corpus fetch --output swebench-rows.json --length 20
af corpus import-swebench swebench-rows.json --output corpus.jsonl
af corpus validate corpus.jsonl
```

To evaluate **causal localization**, attach an Agent Forensics `trace_path` and an
independently verified `expected_cause` to each corpus row. Metadata-only rows are
kept for provenance but are not counted as localization results.

This separation avoids claiming that issue-resolution success and causal
localization are the same benchmark. SWE-bench supplies real issue/patch/test
pairs; Agent Forensics supplies recorded trajectories and intervention labels.
