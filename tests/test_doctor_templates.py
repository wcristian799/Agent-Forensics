import py_compile
import tempfile
import unittest
from pathlib import Path

from agent_forensics.doctor import run_doctor
from agent_forensics.templates import ADAPTERS, write_sdk_example


class DoctorTemplateTests(unittest.TestCase):
    def test_doctor_required_checks_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            report = run_doctor(Path(temp) / "traces")
            self.assertTrue(report.healthy)
            self.assertIn("python", {check.name for check in report.checks})

    def test_sdk_example_is_valid_python(self):
        with tempfile.TemporaryDirectory() as temp:
            output = write_sdk_example(Path(temp) / "instrument.py")
            py_compile.compile(str(output), doraise=True)
            self.assertIn("langgraph", ADAPTERS)


if __name__ == "__main__":
    unittest.main()
