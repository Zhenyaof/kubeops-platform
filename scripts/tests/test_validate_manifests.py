import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import validate_manifests as validator


class ManifestValidatorTests(unittest.TestCase):

    def setUp(self):
        validator.errors.clear()
        validator.resource_ids.clear()
        validator.validated_files = 0
        validator.validated_resources = 0
        self.temp_dir = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def run_validator(self):
        output = io.StringIO()
        with patch.object(validator, "MANIFEST_DIRS", [self.directory]):
            with contextlib.redirect_stdout(output):
                result = validator.main()
        return result, output.getvalue()

    def test_valid_manifest_passes(self):
        (self.directory / "valid.yaml").write_text("""
apiVersion: v1
kind: Service
metadata:
  name: test-service
spec:
  selector:
    app: test
""")
        result, output = self.run_validator()
        self.assertEqual(result, 0)
        self.assertIn("passed validation", output)

    def test_invalid_yaml_fails(self):
        (self.directory / "invalid.yaml").write_text("""
apiVersion: v1
kind: Service
metadata:
  name: [invalid
""")
        result, output = self.run_validator()
        self.assertEqual(result, 1)
        self.assertIn("unable to parse YAML", output)

    def test_duplicate_resource_fails(self):
        (self.directory / "duplicate.yaml").write_text("""
apiVersion: v1
kind: Service
metadata:
  name: duplicate
---
apiVersion: v1
kind: Service
metadata:
  name: duplicate
""")
        result, output = self.run_validator()
        self.assertEqual(result, 1)
        self.assertIn("duplicate resource", output)

    def test_mismatched_workload_selector_fails(self):
        (self.directory / "deployment.yaml").write_text("""
apiVersion: apps/v1
kind: Deployment
metadata:
  name: test
spec:
  selector:
    matchLabels:
      app: expected
  template:
    metadata:
      labels:
        app: different
    spec:
      containers:
        - name: test
          image: nginx
""")
        result, output = self.run_validator()
        self.assertEqual(result, 1)
        self.assertIn("does not match", output)


if __name__ == "__main__":
    unittest.main()
