import unittest

from agent_forensics.redaction import REDACTED, redact_mapping, redact_text


class RedactionTests(unittest.TestCase):
    def test_redacts_bearer_and_api_key(self):
        value = redact_text("Authorization: Bearer abc.def.ghi key=sk-abcdefghijklmnop")
        self.assertNotIn("abc.def.ghi", value)
        self.assertNotIn("sk-abcdefghijklmnop", value)

    def test_redacts_secret_keys_recursively(self):
        value = redact_mapping({"api_key": "abc", "nested": {"password": "secret", "safe": "ok"}})
        self.assertEqual(value["api_key"], REDACTED)
        self.assertEqual(value["nested"]["password"], REDACTED)
        self.assertEqual(value["nested"]["safe"], "ok")

    def test_assignment_redaction(self):
        self.assertEqual(redact_text("token=abcdef"), "token=[REDACTED]")


if __name__ == "__main__":
    unittest.main()
