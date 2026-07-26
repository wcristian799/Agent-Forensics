import unittest
from agent_forensics.redaction import REDACTED, RedactionPolicy, redact_text, redact_url


class AdvancedRedactionTests(unittest.TestCase):
    def test_jwt_pem_and_url_query_redaction(self):
        jwt = "eyJabcdefgh.abcdefghijk.abcdefghijk"
        self.assertNotIn(jwt, redact_text(jwt))
        pem = "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----"
        self.assertEqual(redact_text(pem), REDACTED)
        url = redact_url("https://x.test/path?token=abc&ok=value")
        self.assertIn("token=%5BREDACTED%5D", url); self.assertIn("ok=value", url)

    def test_custom_and_email_policy(self):
        policy = RedactionPolicy.from_patterns([r"customer-\d+"], redact_emails=True)
        value = redact_text("a@b.com customer-123", policy)
        self.assertNotIn("a@b.com", value); self.assertNotIn("customer-123", value)


if __name__ == "__main__": unittest.main()
