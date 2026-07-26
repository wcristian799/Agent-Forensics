import json
import tempfile
import unittest
from pathlib import Path

from agent_forensics.backends import LocalDirectoryBackend, S3TraceBackend
from agent_forensics.exporters import export_causal_graph, export_otel, export_trace_json
from agent_forensics.recorder import record_command


class FakeS3:
    def __init__(self): self.uploads=[]
    def upload_file(self,path,bucket,key): self.uploads.append((path,bucket,key))


class ExporterBackendTests(unittest.TestCase):
    def test_exports_and_local_storage(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"root";root.mkdir();(root/"run.py").write_text("print('x')",encoding="utf-8")
            bundle=record_command(["python3","run.py"],cwd=root,store=Path(temp)/"traces")
            json_path=export_trace_json(bundle.path,Path(temp)/"trace.json")
            graph_path=export_causal_graph(bundle.path,Path(temp)/"graph.json")
            otel=export_otel(bundle.path,Path(temp)/"otel.json")
            self.assertTrue(json_path.exists() and graph_path.exists())
            self.assertIn("resourceSpans",otel)
            copied=LocalDirectoryBackend(Path(temp)/"remote").put(bundle.path)
            self.assertTrue(Path(copied,"manifest.json").exists())

    def test_s3_backend_uses_client(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"root";root.mkdir();(root/"run.py").write_text("print('x')",encoding="utf-8")
            bundle=record_command(["python3","run.py"],cwd=root,store=Path(temp)/"traces")
            fake=FakeS3();location=S3TraceBackend("bucket",client=fake).put(bundle.path)
            self.assertTrue(fake.uploads)
            self.assertTrue(location.startswith("s3://bucket/"))


if __name__ == "__main__":
    unittest.main()

class MinioBackendTests(unittest.TestCase):
    def test_minio_endpoint_is_forwarded_to_boto3(self):
        import sys
        from types import SimpleNamespace
        client = object()
        fake = SimpleNamespace(client=lambda service, endpoint_url=None, region_name=None: (client, service, endpoint_url, region_name))
        with unittest.mock.patch.dict(sys.modules, {"boto3": fake}):
            backend = S3TraceBackend("bucket", endpoint_url="http://localhost:9000", region="us-east-1")
        self.assertEqual(backend.client[2], "http://localhost:9000")
