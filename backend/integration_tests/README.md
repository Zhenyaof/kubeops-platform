# Integration tests

These tests call a **real backend running in a real cluster** (Kind in CI). The backend uses the `fastapi-sa` ServiceAccount, so the tests check the code and the RBAC rules together. The unit tests in `../tests/` use a mocked Kubernetes API instead.

Without `KUBEOPS_IT_API_URL` every test is skipped, and the normal `pytest` run (`testpaths = ["tests"]`) does not collect this folder.

## Run

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest integration_tests -v --no-cov
```

`--no-cov` is needed: the app runs inside the cluster, not in the test process, so coverage would be 0% and fail the 95% threshold.

## Environment variables

| Variable | Required | Example | Purpose |
|---|---|---|---|
| `KUBEOPS_IT_API_URL` | yes | `http://127.0.0.1:8000` | Backend URL, e.g. through `kubectl port-forward` |
| `KUBEOPS_IT_API_KEY` | when auth is on | value from the test Secret | Sent as `X-API-Key`. The `401` tests run only when it is set |
| `KUBECONFIG` | yes (default `~/.kube/config`) | Kind's admin kubeconfig | Only to create and delete the test objects |
| `KUBEOPS_IT_EXPECT_METRICS` | no (default `false`) | `true` | `true`: metrics tests must pass. `false`: they are skipped |

## What the suite does

Before the tests it creates the namespace `kubeops-it` with a Deployment `it-web` (2 × `busybox:1.36` Pods that print `KUBEOPS-IT-LOG-LINE`) and a Service `it-web`. It waits for the backend's `/ready` (up to 120 s) and for the Deployment (up to 180 s). The namespace is deleted at the end, and also at the start if an earlier run left it behind.

| Area | Checks |
|---|---|
| Health and auth | `/health`, `/ready` returns the Kubernetes version, `401` without or with a wrong key, `X-Request-ID` is returned |
| Resources | Namespaces, Ready Nodes, Pods with namespace filter, Deployment rollout reaches `complete`, Services |
| Pods | Pod details (Ready condition, running container), real log line, `previous=true` without a restart → `400`, Pod Events |
| API behavior | Pagination with a real continue token, missing Pod → `404`, invalid name → `422` |
| Metrics | Pod and Node CPU/memory, waiting up to 180 s for metrics-server's first values |

## CI setup (DevOps side)

1. Create a Kind cluster and load or pull the backend image.
2. Apply the `kubeops` namespace, `fastapi-sa`, the ClusterRole and binding, the backend Deployment and Service.
3. Enable auth with a test key: `KUBEOPS_AUTH_ENABLED=true` and `KUBEOPS_API_KEYS` from a test Secret.
4. Optional: install metrics-server with `--kubelet-insecure-tls` (needed on Kind) and set `KUBEOPS_IT_EXPECT_METRICS=true`.
5. Port-forward the Service and run the tests:

```bash
kubectl -n kubeops rollout status deployment/kubeops-backend --timeout=180s
kubectl -n kubeops port-forward svc/kubeops-backend 8000:8000 &

cd backend
KUBEOPS_IT_API_URL=http://127.0.0.1:8000 \
KUBEOPS_IT_API_KEY="$TEST_API_KEY" \
KUBEOPS_IT_EXPECT_METRICS=true \
python -m pytest integration_tests -v --no-cov
```

The test Pods use `busybox:1.36`, so the CI runner needs access to Docker Hub (or the image must be preloaded into Kind).
