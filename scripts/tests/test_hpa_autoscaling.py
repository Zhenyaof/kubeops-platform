import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/test_hpa_autoscaling.sh"

FAKE_KUBECTL = r'''#!/usr/bin/env python3
import os
import sys

args = [
    arg for arg in sys.argv[1:]
    if not arg.startswith("--request-timeout=")
]

def output(value):
    print(value)

if not args:
    sys.exit(1)

if args[0] == "top":
    sys.exit(1 if os.getenv("FAKE_FAIL_TOP") else 0)

if args[0] == "get":
    kind = args[1]

    if kind == "hpa":
        query = args[-1].removeprefix("jsonpath=")

        values = {
            "{.spec.minReplicas}": "1",
            "{.spec.maxReplicas}": "3",
            "{.spec.metrics[0].resource.target.averageUtilization}":
                os.getenv("FAKE_CPU_TARGET", "70"),
            "{.spec.metrics[0].resource.name}": "cpu",
            "{.spec.scaleTargetRef.name}": "kubeops-backend",
        }

        if query not in values:
            sys.exit(1)

        output(values[query])
        sys.exit(0)

    if kind == "pods":
        output("fake-backend-pod")
        sys.exit(0)

    if kind == "pod":
        ready = os.getenv("FAKE_POD_READY", "true")
        output(ready)
        sys.exit(0)

if args[0] == "exec":
    sys.exit(1 if os.getenv("FAKE_FAIL_EXEC") else 0)

sys.exit(1)
'''


class HpaAutoscalingScriptTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.fake_bin = Path(self.temp.name)

        kubectl = self.fake_bin / "kubectl"
        kubectl.write_text(FAKE_KUBECTL, encoding="utf-8")
        kubectl.chmod(0o755)

        self.env = os.environ.copy()
        self.env["PATH"] = (
            str(self.fake_bin) + os.pathsep + self.env.get("PATH", "")
        )

    def tearDown(self):
        self.temp.cleanup()

    def run_script(self, *args, extra_env=None, path=None):
        env = self.env.copy()

        if extra_env:
            env.update(extra_env)

        if path is not None:
            env["PATH"] = path

        return subprocess.run(
            ["/bin/bash", str(SCRIPT), *args],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )

    def test_dry_run_succeeds(self):
        result = self.run_script("--dry-run")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("HPA configuration and backend health verified",
                      result.stdout)
        self.assertIn("DRY RUN:", result.stdout)

    def test_invalid_mode_is_rejected(self):
        result = self.run_script("--invalid")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Usage:", result.stderr)

    def test_wrong_cpu_target_is_rejected(self):
        result = self.run_script(
            "--dry-run",
            extra_env={"FAKE_CPU_TARGET": "80"},
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Expected CPU target=70", result.stderr)

    def test_missing_metrics_are_rejected(self):
        result = self.run_script(
            "--dry-run",
            extra_env={"FAKE_FAIL_TOP": "1"},
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Pod metrics unavailable", result.stderr)

    def test_unready_backend_pod_is_rejected(self):
        result = self.run_script(
            "--dry-run",
            extra_env={"FAKE_POD_READY": "false"},
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Backend health check failed", result.stderr)

    def test_backend_health_failure_is_rejected(self):
        result = self.run_script(
            "--dry-run",
            extra_env={"FAKE_FAIL_EXEC": "1"},
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Backend health check failed", result.stderr)

    def test_missing_kubectl_is_rejected(self):
        empty_path = self.fake_bin / "empty-path"
        empty_path.mkdir()

        result = self.run_script(
            "--dry-run",
            path=str(empty_path),
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("kubectl is required", result.stderr)


if __name__ == "__main__":
    unittest.main()
