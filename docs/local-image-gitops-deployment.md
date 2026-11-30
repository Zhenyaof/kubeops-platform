# Local Image Deployment with Argo CD

## 1. Overview

This document describes the local-image deployment workflow used to deploy the KubeOps FastAPI backend through Kubernetes and Argo CD.

The workflow uses a locally built container image imported into the Kubernetes containerd runtime. Argo CD then applies the deployment configuration stored in Git.

This approach is intended for a local Kubernetes lab environment and does not require a public container registry.

## 2. Deployment Workflow

The deployment process consists of the following steps:

1. Build the FastAPI backend image locally using Podman.
2. Export the image as a TAR archive.
3. Import the image into the Kubernetes containerd runtime.
4. Update the backend Deployment manifest with the new image tag.
5. Configure `imagePullPolicy: Never` because the image is already available locally.
6. Commit and push the manifest change through a feature branch.
7. Merge the pull request into the `main` branch.
8. Refresh and manually synchronize the `kubeops-app` application in Argo CD.
9. Verify synchronization status, application health, and Kubernetes rollout.
10. Test the deployed backend APIs.

## 3. Build and Import the Container Image

Build the backend image:

    podman build -t localhost/kubeops-backend:cd-test ./backend

Export the image:

    podman save -o /tmp/kubeops-backend-cd-test.tar localhost/kubeops-backend:cd-test

Import the image into containerd:

    sudo ctr -n k8s.io images import /tmp/kubeops-backend-cd-test.tar

Verify that the image is available:

    sudo ctr -n k8s.io images ls | grep kubeops-backend

## 4. Kubernetes Deployment Configuration

The backend Deployment manifest is located at:

`deploy/kubernetes/fastapi-deployment.yaml`

The image configuration uses the locally imported image:

    image: localhost/kubeops-backend:cd-test
    imagePullPolicy: Never

The image tag in the manifest must match the image imported into containerd.

The `Never` pull policy tells Kubernetes to use the locally available image instead of attempting to download it from a registry.

## 5. GitOps Deployment with Argo CD

After updating the Deployment manifest:

1. Create a feature branch.
2. Commit and push the manifest change.
3. Open a pull request.
4. Merge the pull request into `main`.
5. Refresh the Argo CD application.
6. Manually synchronize `kubeops-app`.

The Argo CD application uses:

- **Application:** `kubeops-app`
- **Repository:** `Zhenyaof/kubeops-platform`
- **Branch:** `main`
- **Manifest path:** `deploy/kubernetes`
- **Destination namespace:** `default`

Automatic synchronization and pruning remain disabled.

## 6. Deployment Verification

Check the Argo CD application:

    kubectl get application kubeops-app -n argocd

Expected status:

- Sync Status: `Synced`
- Health Status: `Healthy`

Check the backend rollout:

    kubectl rollout status deployment/kubeops-backend -n kubeops

Check the backend Pods:

    kubectl get pods -n kubeops -l app.kubernetes.io/name=kubeops-backend

The backend Pod should be in the `Running` state and show `1/1` Ready.

## 7. API Smoke Tests

The backend APIs are exposed through the Nginx LoadBalancer at `192.168.166.10`.

Check backend health:

    curl -i http://192.168.166.10/health

Check the OpenAPI specification:

    curl -s http://192.168.166.10/openapi.json

Check Kubernetes events:

    curl -i http://192.168.166.10/api/v1/cluster/events

Check Pod logs using the current backend Pod name:

    curl -i http://192.168.166.10/api/v1/cluster/pods/kubeops/<pod-name>/logs

Successful responses with HTTP `200 OK` confirm that the tested endpoints are accessible through the deployment.

## 8. Current Milestone and Limitations

The local-image GitOps deployment milestone has been completed and verified.

The following capabilities were demonstrated:

- Local backend image build using Podman.
- Image export and import into containerd.
- Git-based Kubernetes Deployment configuration.
- Manual Argo CD synchronization.
- Successful Kubernetes rollout.
- Successful API smoke tests, including Events and Pod Logs.

Current limitations and future improvements:

- This workflow is designed for a local Kubernetes lab.
- The image must be imported into every node that may run the backend Pod.
- Image publishing and deployment are not yet fully automated through CI/CD.
- Private GHCR image-pull authentication remains a separate future task.
- Automated image updates and continuous deployment can be introduced in a later phase.
