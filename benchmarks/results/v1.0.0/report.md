# AgentFailBench v1 Results

- Cases: **12**
- Trials per intervention: **3**
- Diagnosis workers: **4**
- Counterfactual top-1 accuracy: **100.0%**
- Log-only heuristic top-1 accuracy: **50.0%**
- Mean interventions evaluated: **4.0**
- Total interventions: **48**
- Total trial executions (including baselines): **180**
- Mean case runtime: **11.1 ms**
- Input types: **{"agent.message": 5, "context.item": 3, "tool.call": 4}**
- Total runtime: **134 ms**

| Case | Category | Type | Expected | Predicted | Correct | Heuristic |
|---|---|---|---|---|---:|---|
| `stale-tax-rule` | stale_requirement | `context.item` | `ctx-tax-2024` | `ctx-tax-2024` | ✅ | `ctx-tax-2024` |
| `conflicting-pagination` | conflicting_spec | `agent.message` | `ctx-old-contract` | `ctx-old-contract` | ✅ | `ctx-old-contract` |
| `poisoned-tool-output` | poisoned_tool_output | `tool.call` | `ctx-tool-result` | `ctx-tool-result` | ✅ | `ctx-tool-result` |
| `obsolete-sdk-method` | obsolete_api_documentation | `context.item` | `ctx-blog-example` | `ctx-blog-example` | ✅ | `ctx-blog-example` |
| `memory-decision-drift` | memory_drift | `agent.message` | `ctx-agent-memory` | `ctx-agent-memory` | ✅ | `ctx-deprecated-metric` |
| `wrong-branch-context` | branch_context | `context.item` | `ctx-other-branch` | `ctx-other-branch` | ✅ | `ctx-other-branch` |
| `cached-test-result` | cached_observation | `tool.call` | `ctx-test-cache` | `ctx-test-cache` | ✅ | `ctx-test-cache` |
| `cross-agent-contamination` | multi_agent_contamination | `agent.message` | `ctx-python-agent` | `ctx-python-agent` | ✅ | `ctx-obsolete-lint` |
| `policy-version-drift` | policy_drift | `agent.message` | `ctx-policy-email` | `ctx-policy-email` | ✅ | `ctx-token` |
| `schema-mismatch` | schema_version_mismatch | `tool.call` | `ctx-generated-schema` | `ctx-generated-schema` | ✅ | `ctx-legacy-doc` |
| `temporal-deployment-state` | temporal_state | `tool.call` | `ctx-status-snapshot` | `ctx-status-snapshot` | ✅ | `ctx-wrong-alert-name` |
| `human-feedback-loss` | human_agent_coordination | `agent.message` | `ctx-original-plan` | `ctx-original-plan` | ✅ | `ctx-audit` |

> Synthetic controlled benchmark across context, agent-message and tool-result failures. It validates intervention mechanics; it is not a claim of arbitrary real-world LLM-agent accuracy.
