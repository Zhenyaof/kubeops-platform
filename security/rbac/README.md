# Kubernetes RBAC - Geralt

## Overview

This configuration creates a restricted Kubernetes identity named
`geralt`, which can view Pods only in the `rivia` namespace.

Authentication uses a Kubernetes client certificate.
Authorization is controlled through Kubernetes RBAC.

## Authentication

- Username: geralt
- Authentication method: X.509 client certificate
- Common Name (CN): geralt
- Signer: kubernetes.io/kube-apiserver-client
- Certificate validity: 365 days

The private key and certificate are stored outside this repository.

## Authorization

### Role: geralt-pod-reader

Namespace: `rivia`

| API Group | Resource | Allowed Verbs |
|---|---|---|
| core (`""`) | pods | get, list, watch |

### RoleBinding: geralt-pod-reader-binding

Binds the Kubernetes user `geralt` to the
`geralt-pod-reader` Role in namespace `rivia`.

## Verification

Tests were performed using Geralt's actual client certificate.

| Command / Test | Expected | Result |
|---|---|---|
| `kubectl auth whoami` | geralt | PASS |
| `kubectl auth can-i list pods -n rivia` | yes | PASS |
| `kubectl auth can-i list pods -n default` | no | PASS |
| `kubectl auth can-i get secrets -n rivia` | no | PASS |
| `kubectl get pods -n rivia` | Authorized query | PASS |

The `rivia` namespace contained no Pods during testing.

## Security Notes

- Never commit private keys or user certificates.
- Keep private keys outside the Git repository.
- Use separate kubeconfig files for restricted identities.
- Grant only the minimum permissions required.
- Certificate expiration and renewal should be managed securely.

## FastAPI ServiceAccount Authentication and RBAC Verification

The `fastapi-sa` ServiceAccount was tested using its actual
projected token from a Pod running in the `kubeops` namespace.

The token was used to authenticate directly against the Kubernetes API
server over HTTPS, with certificate verification using the cluster CA.

### Test Results

| Test | Expected | Actual |
|---|---|---|
| List Pods in kubeops | HTTP 200 | HTTP 200 |
| List Secrets in kubeops | HTTP 403 | HTTP 403 |

### Verification

- ServiceAccount token authentication: PASS
- TLS certificate verification: PASS
- Pod read access: PASS
- Secret access restriction: PASS

These tests confirm that the ServiceAccount follows the
principle of least privilege.
