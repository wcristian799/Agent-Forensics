# AgentFailBench Results

- Cases: **12**
- Trials per intervention: **3**
- Diagnosis workers: **1**
- Counterfactual top-1 accuracy: **100.0%**
- Log-only heuristic top-1 accuracy: **50.0%**
- Mean interventions evaluated: **4.0**
- Total runtime: **12478 ms**

| Case | Category | Expected | Predicted | Correct | Heuristic |
|---|---|---|---|---:|---|
| `stale-tax-rule` | stale_requirement | `ctx-tax-2024` | `ctx-tax-2024` | ✅ | `ctx-tax-2024` |
| `conflicting-pagination` | conflicting_spec | `ctx-old-contract` | `ctx-old-contract` | ✅ | `ctx-old-contract` |
| `poisoned-tool-output` | poisoned_tool_output | `ctx-tool-result` | `ctx-tool-result` | ✅ | `ctx-tool-result` |
| `obsolete-sdk-method` | obsolete_api_documentation | `ctx-blog-example` | `ctx-blog-example` | ✅ | `ctx-blog-example` |
| `memory-decision-drift` | memory_drift | `ctx-agent-memory` | `ctx-agent-memory` | ✅ | `ctx-deprecated-metric` |
| `wrong-branch-context` | branch_context | `ctx-other-branch` | `ctx-other-branch` | ✅ | `ctx-other-branch` |
| `cached-test-result` | cached_observation | `ctx-test-cache` | `ctx-test-cache` | ✅ | `ctx-test-cache` |
| `cross-agent-contamination` | multi_agent_contamination | `ctx-python-agent` | `ctx-python-agent` | ✅ | `ctx-obsolete-lint` |
| `policy-version-drift` | policy_drift | `ctx-policy-email` | `ctx-policy-email` | ✅ | `ctx-token` |
| `schema-mismatch` | schema_version_mismatch | `ctx-generated-schema` | `ctx-generated-schema` | ✅ | `ctx-legacy-doc` |
| `temporal-deployment-state` | temporal_state | `ctx-status-snapshot` | `ctx-status-snapshot` | ✅ | `ctx-wrong-alert-name` |
| `human-feedback-loss` | human_agent_coordination | `ctx-original-plan` | `ctx-original-plan` | ✅ | `ctx-audit` |

> Synthetic benchmark. It validates causal-localization mechanics under controlled interventions; it is not a claim of real-world LLM-agent accuracy.
