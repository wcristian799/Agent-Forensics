import unittest

from agent_forensics.cli import build_parser


class CliTests(unittest.TestCase):
    def test_parser_has_v1_commands(self):
        parser = build_parser()
        commands = {
            "inspect": ["inspect", "/tmp/trace"],
            "server": ["server"],
            "doctor": ["doctor"],
            "verify": ["verify", "/tmp/trace"],
            "pack": ["pack", "/tmp/trace", "--output", "/tmp/x.aftrace"],
            "unpack": ["unpack", "/tmp/x.aftrace"],
            "sdk": ["sdk", "adapters"],
            "demo": ["demo", "--trials", "1"],
            "integrations": ["integrations", "status"],
        }
        for expected, argv in commands.items():
            with self.subTest(command=expected):
                self.assertEqual(parser.parse_args(argv).subcommand, expected)


if __name__ == "__main__":
    unittest.main()
