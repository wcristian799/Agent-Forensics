# Integration examples

- `framework_adapters.py`: emits stable events through LangGraph, AG2/AutoGen, CrewAI, OpenAI Agents and MCP adapters without installing those frameworks.
- `github-actions.yml`: records, diagnoses, writes a CI summary and posts to GitHub.
- `gitlab-ci.yml`: records, diagnoses and posts a GitLab issue note.
- `slack.sh`: sends a diagnosis to an incoming Slack webhook.
- `otel-collector.yaml`: local OTLP/HTTP collector configuration.

Check runtime readiness without making external requests:

```bash
af integrations status
```

Run the adapter example:

```bash
af record --name adapter-demo -- python examples/integrations/framework_adapters.py
```
