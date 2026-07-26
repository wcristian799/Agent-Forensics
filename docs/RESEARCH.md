# Research Protocol

## Research question

Can targeted counterfactual replay localize causal failures in software-engineering agents more accurately than log-only analysis?

## Core hypothesis

Given a reproducible failed agent execution and a set of mutable inputs, interventions that remove or replace a causal context item, message or tool result will produce a statistically and operationally meaningful increase in task success.

## Hypotheses

- **H1 — Localization:** intervention-based diagnosis has higher top-k accuracy than log-only baselines.
- **H2 — Recovery:** the top-ranked intervention converts a meaningful fraction of failed executions into successful executions.
- **H3 — Efficiency:** checkpoint replay reduces repeated setup cost compared with complete reruns.
- **H4 — Minimality:** delta debugging reduces failed traces without losing failure reproducibility.
- **H5 — Stability:** causal lift persists across repeated trials, seeds and equivalent environments.
- **H6 — Modality:** message and tool-result interventions recover failures that context-only diagnosis misses.
- **H7 — Virtualization:** network cassette replay increases baseline reproduction rate on API-dependent agents.

## AgentFailBench-Synthetic

The included suite contains 12 deterministic cases with hidden known ground truth: 3 causal context items, 5 causal agent messages and 4 causal tool results. Each case contains:

- current/correct input;
- unrelated distractors;
- one later input that overwrites the correct claim;
- optional known-good replacement;
- executable or structured success criterion.

The diagnosis engine does not read the `causal_id`; it observes only success or failure after interventions. The synthetic suite creates deterministic trace fixtures and uses a structured claims evaluator to avoid process-startup noise. Real command recording and restored subprocess replay are covered separately by integration and release-smoke tests.

### Metrics

- top-1 and top-k localization;
- failure-to-success recovery;
- mean reciprocal rank;
- interventions evaluated;
- wall-clock runtime;
- baseline reproduction rate;
- confidence calibration;
- minimal-subset reduction;
- network cassette hit/reproduction rate.

### Transparent baseline

The current log-only baseline ranks inputs by suspicious terms such as `stale`, `deprecated`, `legacy`, `cached` and `untrusted`.

Checked-in result:

- counterfactual top-1: 100%;
- keyword baseline top-1: 50%;
- mean interventions: 4.0.

These results validate mechanics under controlled faults and do not support a real-world accuracy claim.

## Real-world bridge

The repository includes a SWE-bench schema importer rather than redistributing the complete dataset and Docker images.

Workflow:

1. import issue/patch/test metadata;
2. execute an agent against the pinned task environment;
3. record the trajectory with Agent Forensics;
4. establish a cause through accepted repair, controlled fault injection or independent review;
5. attach `trace_path` and `expected_cause` to the corpus row;
6. evaluate causal top-1 with `af corpus evaluate`.

Metadata-only rows are not counted as causal-localization observations.

## Ground-truth acceptance

A trace should enter a real-world localization benchmark only when at least one is available:

1. a human-verified causal intervention;
2. an accepted patch plus a reproducible trace-level intervention;
3. controlled fault injection with hidden cause metadata;
4. agreement from two independent reviewers plus replay evidence.

Multiple independently successful interventions should be represented as a set rather than forced into a unique label.

## Experimental arms

- keyword/statistical log heuristics;
- log-only LLM diagnosis;
- context removal;
- context removal plus replacement;
- context/message/tool interventions;
- intervention proposal by an LLM plus active verification;
- oracle intervention upper bound.

## Controls

- fixed initial commit and checkpoint digest;
- pinned dependency/container environment;
- recorded network responses where permitted;
- multiple seeds or deterministic model settings;
- blind scoring against hidden ground truth;
- explicit separation between localization and repair generation;
- cost and wall-clock accounting.

## Statistical analysis

For paired binary outcomes:

- bootstrap confidence intervals;
- McNemar tests;
- top-k accuracy and mean reciprocal rank;
- calibration curves.

For cost/latency:

- median and interquartile range;
- paired nonparametric tests;
- tokens, model calls, process starts and checkpoint restoration time.

For stochastic interventions:

- hierarchical models or mixed effects by repository/task;
- sensitivity analysis over success thresholds;
- report all successful alternatives rather than only one top label.

## Reproduction

```bash
python3 -m pip install -e .
python3 -m unittest discover -s tests -v
af benchmark --cases benchmarks/cases.json --output benchmark-results --trials 1
```

Every synthetic result points to a generated trace bundle. Reports are emitted as JSON and Markdown.

## Publication-shaped contributions

A mature evaluation could support these contributions:

1. a portable causal trace schema for coding agents;
2. verified interventions over context, messages and tool results;
3. deterministic workspace/network replay;
4. delta-debugged minimal failing trajectories;
5. AgentFailBench with synthetic and independently labeled real traces;
6. empirical comparison against log-only debugging.
