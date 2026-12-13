"""Settings and helpers shared by the integration tests."""

import json
import os
import time

import urllib3


API_URL = os.getenv("KUBEOPS_IT_API_URL", "").rstrip("/")
API_KEY = os.getenv("KUBEOPS_IT_API_KEY") or None
EXPECT_METRICS = os.getenv("KUBEOPS_IT_EXPECT_METRICS", "false").lower() == "true"

NAMESPACE = "kubeops-it"
APP_NAME = "it-web"
REPLICAS = 2
# Printed by every test Pod, so the logs endpoint can be checked exactly
LOG_MARKER = "KUBEOPS-IT-LOG-LINE"
IMAGE = "busybox:1.36"


def eventually(check, timeout=120, interval=2, message="condition"):
    # Real clusters are slow: retry until check() returns a truthy value
    deadline = time.monotonic() + timeout
    last_error = None

    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except (AssertionError, urllib3.exceptions.HTTPError) as exc:
            last_error = exc

        time.sleep(interval)

    raise AssertionError(f"Timed out after {timeout}s waiting for {message}: {last_error}")


class Response:
    def __init__(self, raw):
        self.status = raw.status
        self.headers = raw.headers
        self.text = raw.data.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.text)


class BackendClient:
    def __init__(self, base_url, api_key):
        self.base_url = base_url
        self.api_key = api_key
        self.http = urllib3.PoolManager(
            timeout=urllib3.Timeout(connect=5, read=30),
            retries=False
        )

    def get(self, path, params=None, headers=None, with_key=True):
        all_headers = dict(headers or {})

        if with_key and self.api_key:
            all_headers["X-API-Key"] = self.api_key

        raw = self.http.request(
            "GET",
            self.base_url + path,
            fields=params,
            headers=all_headers
        )

        return Response(raw)
