import unittest
from unittest.mock import patch

from agent_forensics.integrations import integration_status


class IntegrationStatusTests(unittest.TestCase):
    @patch("agent_forensics.integrations.shutil.which")
    @patch("agent_forensics.integrations.importlib.util.find_spec")
    def test_readiness_matrix_covers_adapters_notifications_storage_and_sandbox(self, find_spec, which):
        find_spec.side_effect = lambda name: object() if name in {"langgraph", "boto3", "psycopg", "cryptography"} else None
        which.side_effect = lambda name: f"/usr/bin/{name}"
        checks = integration_status({
            "GITHUB_TOKEN": "x",
            "GITLAB_TOKEN": "x",
            "SLACK_WEBHOOK_URL": "https://hooks.test",
            "AF_DATABASE_URL": "postgresql://example",
            "AF_S3_ENDPOINT_URL": "http://minio:9000",
            "AF_PASSPHRASE": "secret",
            "OTEL_EXPORTER_OTLP_ENDPOINT": "http://otel:4318",
        })
        names = {item.name for item in checks}
        self.assertTrue({"LangGraph", "GitHub", "GitLab", "Slack", "S3 / MinIO", "PostgreSQL", "Docker replay", "MCP"}.issubset(names))
        github = next(item for item in checks if item.name == "GitHub")
        self.assertTrue(github.available)
        self.assertTrue(github.configured)
        crew = next(item for item in checks if item.name == "CrewAI")
        self.assertTrue(crew.available)
        self.assertFalse(crew.configured)


if __name__ == "__main__":
    unittest.main()
