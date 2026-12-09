# KubeOps Security Hardening

## 1. RBAC Least Privilege

The FastAPI backend uses the `fastapi-sa` ServiceAccount.

Its `fastapi-cluster-reader` ClusterRole grants:

- `get` and `list` on Pods, Services, Namespaces, Nodes, Events and Deployments.
- `get` on Pod logs.

Unnecessary `watch` permissions have been removed.

The backend has no Secrets access or Kubernetes write permissions.

The ClusterRoleBinding provides cluster-wide read visibility. This is intentional
for the cluster dashboard but remains a security consideration.

## 2. Pod Security Admission

The `kubeops` namespace uses Kubernetes Pod Security Standards:

- Audit: restricted
- Warn: restricted
- Policy version: v1.37

Enforcement is not enabled yet.

The `monitoring` and `redis-lab` namespaces are outside this policy change.

## 3. Backend Container Security

The FastAPI Deployment uses:

- Non-root UID/GID 10001.
- `allowPrivilegeEscalation: false`.
- All Linux capabilities dropped.
- Read-only root filesystem.
- RuntimeDefault seccomp profile.
- CPU and memory requests and limits.
- A dedicated writable temporary volume at `/tmp`.

## 4. API Authentication

Cluster API endpoints require the `X-API-Key` header when authentication
is enabled.

Configuration:

- `KUBEOPS_AUTH_ENABLED=true`
- `KUBEOPS_API_KEYS` supplied from the Kubernetes Secret
  `kubeops-api-keys`.

The API key is generated locally and must never be committed to Git.

The following endpoints remain public for probes and monitoring:

- `/health`
- `/ready`
- `/metrics`

The cluster API is protected under `/api/v1/cluster/*`.

CORS origins must be explicitly configured when browser access is required.

## 5. Health Probes

- Startup probe: `/health`
- Liveness probe: `/health`
- Readiness probe: `/ready`

Readiness checks Kubernetes API connectivity independently of liveness.

## 6. Automated Security Scanning

The GitHub Actions image publishing workflow performs two security checks:

### Python dependency audit

`pip-audit` checks the pinned dependencies in
`backend/requirements.txt` for known vulnerabilities.

### Container image scanning

Trivy scans the locally built backend image before publishing.

The pipeline fails when fixable HIGH or CRITICAL OS/library vulnerabilities
are detected.

Pull requests targeting `main` run the scans but do not publish images.
Images are published to GHCR only after the scans succeed.

These checks identify known dependency and image vulnerabilities. They do
not replace application security reviews or runtime monitoring.

## 7. Known Follow-up Items

- NetworkPolicy enforcement is deferred until the cluster CNI supports it.
- Secret encryption at rest has not yet been verified.
- API key rotation should be documented and operationalized.
- Pod Security Admission enforcement should be considered after workload
  compatibility is established.
- GitHub branch protection should require successful CI and security checks
  before merging.

## 8. Stage 2 Outcome

The security hardening work covers RBAC, workload isolation, API authentication,
dependency auditing and container image vulnerability scanning.

Security controls must be reviewed as the platform evolves.
